import os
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


def search(query: str, session_id: str, k: int = 4) -> list[Document]:
    """Top-k chunks for a query: wide vector search, then cross-encoder rerank."""
    store = get_vectorstore(session_id)
    if not RERANKER_ENABLED:
        return store.similarity_search(query, k=k)
    candidates = store.similarity_search(query, k=max(k, RERANK_CANDIDATES))
    return rerank(query, candidates, top_k=k)
