import math
import os
import re
import threading
from collections import Counter
from functools import lru_cache

from dotenv import load_dotenv
from langchain_classic.embeddings import CacheBackedEmbeddings
from langchain_classic.storage import LocalFileStore
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    VectorParams,
)

from backend.llm_config import EMBEDDING_DIM, get_embeddings
from backend.reranker import RERANK_CANDIDATES, RERANKER_ENABLED, rerank

load_dotenv()

# ── Singletons ────────────────────────────────────────────────────────────────

base_embeddings = get_embeddings()
embedding_file_store = LocalFileStore("./embedding_cache/")
embeddings = CacheBackedEmbeddings.from_bytes_store(
    base_embeddings,
    embedding_file_store,
    namespace=base_embeddings.model,
    query_embedding_cache=True,
    key_encoder="blake2b",
)

# QDRANT_LOCATION=":memory:" (or a folder path) runs Qdrant inside this process instead of
# Qdrant Cloud: exact search, nothing kept after exit unless a path is given. Meant for
# evaluation runs when the cloud cluster is unreachable (the free cluster resets every
# connection when suspended for inactivity). The app keeps using QDRANT_URL.
_QDRANT_LOCATION = os.getenv("QDRANT_LOCATION")
if _QDRANT_LOCATION:
    qdrant_client = (QdrantClient(location=":memory:") if _QDRANT_LOCATION == ":memory:"
                     else QdrantClient(path=_QDRANT_LOCATION))
else:
    qdrant_client = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
        timeout=120,
    )


# ── Collection ───────────────────────────────────────────────────────────────

def get_collection_name(session_id: str) -> str:
    return f"papeer_{session_id.replace('-', '_')}"


@lru_cache(maxsize=None)
def _ensure_payload_indexes(collection_name: str) -> None:
    """Qdrant Cloud only allows filtering on indexed payload fields (used by paper_overviews).

    Idempotent; cached so it runs once per collection per process.
    """
    qdrant_client.create_payload_index(
        collection_name=collection_name,
        field_name="metadata.start_index",
        field_schema=PayloadSchemaType.INTEGER,
    )


def get_vectorstore(session_id: str) -> QdrantVectorStore:
    collection_name = get_collection_name(session_id)
    if not qdrant_client.collection_exists(collection_name):
        qdrant_client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
        _ensure_payload_indexes(collection_name)
    else:
        existing_dim = qdrant_client.get_collection(collection_name).config.params.vectors.size
        if existing_dim != EMBEDDING_DIM:
            raise ValueError(
                f"Qdrant collection '{collection_name}' stores {existing_dim}-dim vectors "
                f"from an older embedding model, but the current model produces "
                f"{EMBEDDING_DIM}-dim vectors. Start a new session or delete that collection."
            )
    return QdrantVectorStore(
        client=qdrant_client,
        collection_name=collection_name,
        embedding=embeddings,
    )


# ── Public API ───────────────────────────────────────────────────────────────

def add_paper(docs: list[Document], session_id: str) -> None:
    get_vectorstore(session_id).add_documents(docs)
    _drop_keyword_index(get_collection_name(session_id))


def list_papers(session_id: str) -> list[str]:
    collection_name = get_collection_name(session_id)
    if not qdrant_client.collection_exists(collection_name):
        return []
    seen: set[str] = set()
    titles: list[str] = []
    offset = None
    while True:
        points, offset = qdrant_client.scroll(
            collection_name=collection_name,
            with_payload=["metadata.title"],  # titles only — this runs on every routed query
            with_vectors=False,
            limit=256,
            offset=offset,
        )
        for point in points:
            title = (point.payload or {}).get("metadata", {}).get("title")
            if title and title not in seen:
                seen.add(title)
                titles.append(title)
        if offset is None:
            break
    return titles


def paper_overviews(session_id: str, excerpt_chars: int = 400) -> list[tuple[str, str]]:
    """(title, opening excerpt) per uploaded paper — tells the router what each paper is about.

    Only fetches chunks that start a page/document (start_index == 0), so it stays
    cheap even for large collections, then keeps the earliest one per title.
    """
    collection_name = get_collection_name(session_id)
    if not qdrant_client.collection_exists(collection_name):
        return []
    _ensure_payload_indexes(collection_name)  # collections created before this index existed
    first: dict[str, tuple[int, str]] = {}
    offset = None
    while True:
        points, offset = qdrant_client.scroll(
            collection_name=collection_name,
            scroll_filter=Filter(must=[FieldCondition(key="metadata.start_index", match=MatchValue(value=0))]),
            with_payload=["page_content", "metadata.title", "metadata.page"],
            with_vectors=False,
            limit=256,
            offset=offset,
        )
        for point in points:
            payload = point.payload or {}
            meta = payload.get("metadata") or {}
            title = meta.get("title")
            if not title:
                continue
            page = meta.get("page") or 0
            if title not in first or page < first[title][0]:
                first[title] = (page, payload.get("page_content") or "")
        if offset is None:
            break
    return [(t, " ".join(text.split())[:excerpt_chars]) for t, (_, text) in first.items()]


# ── Keyword (BM25) search, for hybrid retrieval ──────────────────────────────
# Phase 5 step 4b: vector search alone misses chunks whose wording differs from the
# question but which share its rare words (e.g. g25's user-feedback section on p. 25).
# HYBRID_SEARCH=1 (default) adds the top BM25 chunks to the vector candidates before the
# cross-encoder rerank, so the reranker still decides what is kept. HYBRID_SEARCH=0 restores
# vector-only search. The index is built in memory from the chunks already in Qdrant: no
# re-indexing, no extra embedding calls. Judge-free check on the 21 answerable questions:
# key-term recall 0.858 -> 0.872 (g25 0.49 -> 0.92, g18 0.75 -> 0.95; g20 0.82 -> 0.64).

HYBRID_SEARCH = os.getenv("HYBRID_SEARCH", "1").lower() in ("1", "true", "yes")
KEYWORD_CANDIDATES = int(os.getenv("KEYWORD_CANDIDATES", "20"))
_BM25_K1, _BM25_B = 1.5, 0.75

_KEYWORD_STOP = set("""the a an and or of to in on for with by from as at is are was were be been it its this
that these those which who whom what when where why how than then also such into over under about after
before between their there they them his her has have had not but can may will would could should does
did report says states said""".split())


def _keyword_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*", text.lower())


class _KeywordIndex:
    def __init__(self, docs: list[Document]):
        self.docs = docs
        tokens = [_keyword_tokens(d.page_content) for d in docs]
        self.tfs = [Counter(t) for t in tokens]
        self.lens = [len(t) for t in tokens]
        self.df = Counter(w for t in tokens for w in set(t))
        self.avg_len = (sum(self.lens) / len(self.lens)) if self.lens else 1.0

    def top(self, query: str, n: int) -> list[Document]:
        terms = [w for w in _keyword_tokens(query) if w not in _KEYWORD_STOP]
        N = len(self.docs)
        idf = {w: math.log(1 + (N - self.df[w] + 0.5) / (self.df[w] + 0.5)) for w in set(terms)}
        scores = []
        for i, (tf, length) in enumerate(zip(self.tfs, self.lens)):
            norm = _BM25_K1 * (1 - _BM25_B + _BM25_B * length / self.avg_len)
            s = sum(idf[w] * tf[w] * (_BM25_K1 + 1) / (tf[w] + norm) for w in terms if w in tf)
            if s > 0:
                scores.append((s, i))
        scores.sort(reverse=True)
        return [self.docs[i] for _, i in scores[:n]]


# collection name -> (point count when built, index). Rebuilt when the count changes, so an
# upload from another process (the app while an evaluation runs) is picked up too.
_keyword_indexes: dict[str, tuple[int, _KeywordIndex]] = {}
_keyword_lock = threading.Lock()


def _drop_keyword_index(collection_name: str) -> None:
    with _keyword_lock:
        _keyword_indexes.pop(collection_name, None)


def _keyword_index(collection_name: str) -> _KeywordIndex | None:
    if not qdrant_client.collection_exists(collection_name):
        return None
    count = qdrant_client.count(collection_name=collection_name, exact=True).count
    with _keyword_lock:
        cached = _keyword_indexes.get(collection_name)
        if cached and cached[0] == count:
            return cached[1]
    docs: list[Document] = []
    offset = None
    while True:
        points, offset = qdrant_client.scroll(
            collection_name=collection_name,
            with_payload=["page_content", "metadata"],
            with_vectors=False,
            limit=256,
            offset=offset,
        )
        for point in points:
            payload = point.payload or {}
            docs.append(Document(
                page_content=payload.get("page_content") or "",
                metadata={**(payload.get("metadata") or {}),
                          "_id": point.id, "_collection_name": collection_name},
            ))
        if offset is None:
            break
    index = _KeywordIndex(docs)
    with _keyword_lock:
        _keyword_indexes[collection_name] = (count, index)
    return index


def keyword_search(query: str, session_id: str, k: int = KEYWORD_CANDIDATES) -> list[Document]:
    index = _keyword_index(get_collection_name(session_id))
    return index.top(query, k) if index else []


def search(query: str, session_id: str, k: int = 4) -> list[Document]:
    """Top-k chunks for a query: wide vector search (+ BM25 keyword hits), then cross-encoder rerank."""
    store = get_vectorstore(session_id)
    if not RERANKER_ENABLED:
        return store.similarity_search(query, k=k)
    candidates = store.similarity_search(query, k=max(k, RERANK_CANDIDATES))
    # Before step 4b (vector only): return rerank(query, candidates, top_k=k)
    if HYBRID_SEARCH:
        seen = {d.page_content for d in candidates}
        for doc in keyword_search(query, session_id):
            if doc.page_content not in seen:
                seen.add(doc.page_content)
                candidates.append(doc)
    return rerank(query, candidates, top_k=k)
