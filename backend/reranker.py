"""Cross-encoder reranking of vector-search results.

Vector search (bi-encoder) is fast but coarse: the query and each chunk are
embedded separately. A cross-encoder reads the query and chunk *together*, so
it scores relevance much more precisely. The standard pattern is therefore:

    vector search → top RERANK_CANDIDATES chunks → cross-encoder → best k chunks

Runs locally on CPU via fastembed (ONNX, no PyTorch), so it works the same on
a laptop, in Docker and on AWS. Configure with env vars:

    RERANKER_ENABLED      "true" (default) / "false"
    RERANKER_MODEL        default jinaai/jina-reranker-v1-turbo-en
    RERANK_CANDIDATES     how many vector hits to rerank (default 20)
    RERANKER_CACHE_DIR    where the model is downloaded (default ./model_cache)
"""

import logging
import os
from functools import lru_cache

from langchain_core.documents import Document

logger = logging.getLogger(__name__)

RERANKER_ENABLED = os.getenv("RERANKER_ENABLED", "true").lower() in ("1", "true", "yes")
# ~150 MB, ~0.25 s for 20 chunks on CPU; same top hit as the 5x larger
# bge-reranker-v2-m3 on this project's report in a quick benchmark.
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "jinaai/jina-reranker-v1-turbo-en")
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "20"))
RERANKER_CACHE_DIR = os.getenv("RERANKER_CACHE_DIR", "./model_cache")


@lru_cache(maxsize=1)
def _model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    logger.info("Loading reranker %s", RERANKER_MODEL)
    return TextCrossEncoder(RERANKER_MODEL, cache_dir=RERANKER_CACHE_DIR)


def rerank(query: str, docs: list[Document], top_k: int) -> list[Document]:
    """Return the top_k docs by cross-encoder score, with the score in metadata."""
    if not docs:
        return docs
    scores = list(_model().rerank(query, [d.page_content for d in docs]))
    ranked = sorted(zip(scores, docs), key=lambda pair: pair[0], reverse=True)[:top_k]
    out = []
    for score, doc in ranked:
        # Copy so the caller's Document objects are not mutated.
        out.append(Document(page_content=doc.page_content,
                            metadata={**doc.metadata, "rerank_score": float(score)}))
    return out


def warm_up() -> None:
    """Load the model ahead of the first query (avoids a cold-start delay)."""
    if RERANKER_ENABLED:
        _model()
