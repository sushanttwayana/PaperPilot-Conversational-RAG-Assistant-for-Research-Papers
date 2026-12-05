FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# ── Layer 1: install runtime deps only (cached until requirements.txt changes) ─
# Evaluation (evaluate.py, DeepEval) runs locally from requirements-dev.txt.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Layer 1b: bake the reranker model into the image (no download at startup) ─
ENV RERANKER_MODEL=jinaai/jina-reranker-v1-turbo-en \
    RERANKER_CACHE_DIR=/app/model_cache
RUN python -c "import os; from fastembed.rerank.cross_encoder import TextCrossEncoder; TextCrossEncoder(os.environ['RERANKER_MODEL'], cache_dir=os.environ['RERANKER_CACHE_DIR'])"

# ── Layer 2: backend package ───────────────────────────────────────────────────
COPY backend/ backend/

# ── Layer 3: documents ─────────────────────────────────────────────────────────
COPY documents/ documents/

# ── Layer 4: application files (change most often — last for cache efficiency) ─
COPY app.py ./

# Runtime state (sessions.json, checkpoints.db, embedding_cache/, logs/) is
# created by the app on first use — it is NOT baked into the image, so chat
# history is lost when the container is removed.
RUN mkdir -p logs embedding_cache

# Silences langchain's WebBaseLoader warning (used when a paper is added by URL).
ENV USER_AGENT=rag-paper-app

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
