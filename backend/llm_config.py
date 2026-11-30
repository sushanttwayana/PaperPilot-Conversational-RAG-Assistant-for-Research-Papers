"""Single place that decides which model serves which job.

Every LLM call in the project names a *role* (router, generator, ...). Each role
belongs to a *tier*, and each tier is configured purely through environment
variables, so moving from local development to Docker/AWS never needs a code
change — only a different .env.

    Tier        Roles                          Why
    ─────────   ────────────────────────────   ──────────────────────────────────────────
    router      router                         a wrong route skips retrieval entirely, so
                                               it gets the most accurate cheap model
    fast        relevancy, rewrite, utility    short yes/no or rewrite jobs; runs locally
    generator   agent, generator, verifier     tool use, grounded answers, reasoning
    judge       judge (evaluate.py only)       must differ from the generator family

Per tier, these env vars override the defaults below (TIER = ROUTER / FAST / GENERATOR / JUDGE):

    <TIER>_PROVIDER            "ollama" or "openai_compat"
    <TIER>_MODEL               model name
    <TIER>_BASE_URL            optional; defaults per provider (see below)
    <TIER>_API_KEY             optional; openai_compat defaults to FREELLM_API_KEY
    <TIER>_FALLBACKS           comma list of openai_compat models tried in order when the
                               primary errors (rate limit, provider down, Ollama unreachable)

Provider defaults:
    ollama          base URL = OLLAMA_BASE_URL   (default http://localhost:11434)
    openai_compat   base URL = FREELLM_BASE_URL, key = FREELLM_API_KEY
"""

import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

import httpx
from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from backend.logging_setup import LLM_CALL_LOGGER

load_dotenv()
logger = logging.getLogger(__name__)

# ── Endpoints ─────────────────────────────────────────────────────────────────

FREELLM_BASE_URL = os.environ["FREELLM_BASE_URL"]  # e.g. http://localhost:31415/v1
FREELLM_API_KEY = os.environ["FREELLM_API_KEY"]
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ── Roles → tiers ─────────────────────────────────────────────────────────────

ROLE_TIER = {
    "router": "router",     # retrieve / verify_claim / direct_answer
    "relevancy": "fast",    # are the retrieved chunks relevant? (yes/no)
    "rewrite": "fast",      # rewrite a failed search query
    "utility": "fast",      # /btw web-search decision, session renaming
    "agent": "generator",   # tool-calling retrieval agent
    "generator": "generator",  # final user-facing answers
    "verifier": "generator",   # claim verification reasoning
    "judge": "judge",       # DeepEval judge in evaluate.py
}


@dataclass(frozen=True)
class TierConfig:
    provider: str
    model: str
    temperature: float
    fallbacks: tuple[str, ...] = field(default_factory=tuple)
    base_url: str | None = None
    api_key: str | None = None


# Defaults chosen from measured routing/relevancy accuracy, latency and
# free-tier availability. Override any of them through env vars.
# Free-tier models go in and out of per-minute cooldowns, so every user-facing
# tier ends with FreeLLM's own "auto" router, which picks whichever provider is
# healthy at that moment.
_DEFAULTS = {
    "router": TierConfig(
        provider="openai_compat",
        model="gpt-oss-20b",
        temperature=0.0,
        fallbacks=("gpt-oss-120b", "auto:fast"),
    ),
    "fast": TierConfig(
        provider="ollama",
        model="qwen3:8b",
        temperature=0.0,
        fallbacks=("gpt-oss-20b", "auto:fast"),
    ),
    "generator": TierConfig(
        provider="openai_compat",
        model="gpt-oss-120b",
        temperature=0.2,
        fallbacks=("gemini-3.8-flash", "auto:smart"),
    ),
    # Judge for evaluate.py (test grading and test-question generation).
    # None of these is a gpt-oss or Gemini model, so the judge never grades answers
    # written by its own model family. nemotron-3-super-120b is primary because it can
    # carry a full run: in testing, nemotron-3-ultra-550b (the larger sibling) went into
    # 4-10 minute cooldowns after ~140 calls, so it is the first fallback instead.
    # The fallbacks are visible, not silent: evaluate.py records which model judged
    # every metric, and `--strict-judge` refuses to use anything but the primary.
    # llama-4-scout is served by Cloudflare: a separate free quota when the others cool down.
    "judge": TierConfig(
        provider="openai_compat",
        model="nemotron-3-super-120b",
        temperature=0.0,
        fallbacks=("nemotron-3-ultra-550b", "llama-4-scout", "qwen3.5-397b"),
    ),
}

# FreeLLM answers a 429 with Retry-After (often ~60 s) and the OpenAI client
# sleeps for it before retrying. So every model except the last in a chain gets
# 0 retries — a rate-limited model hands over to the next one instantly — and
# only the last resort retries, since waiting is then the only option left.
_REQUEST_TIMEOUT = 90
_LAST_RESORT_RETRIES = 2


def tier_config(tier: str) -> TierConfig:
    d = _DEFAULTS[tier]
    p = tier.upper()
    fallbacks = os.getenv(f"{p}_FALLBACKS")
    return TierConfig(
        provider=os.getenv(f"{p}_PROVIDER", d.provider),
        model=os.getenv(f"{p}_MODEL", d.model),
        temperature=float(os.getenv(f"{p}_TEMPERATURE", d.temperature)),
        fallbacks=tuple(m.strip() for m in fallbacks.split(",") if m.strip())
        if fallbacks is not None
        else d.fallbacks,
        base_url=os.getenv(f"{p}_BASE_URL", d.base_url),
        api_key=os.getenv(f"{p}_API_KEY", d.api_key),
    )


# ── Model construction ────────────────────────────────────────────────────────

def _openai_compat(model: str, cfg: TierConfig, max_retries: int) -> ChatOpenAI:
    return ChatOpenAI(
        model=model,
        temperature=cfg.temperature,
        base_url=cfg.base_url or FREELLM_BASE_URL,
        api_key=cfg.api_key or FREELLM_API_KEY,
        timeout=_REQUEST_TIMEOUT,
        max_retries=max_retries,
        callbacks=[LLM_CALL_LOGGER],  # on the model, not the chain: keeps LangGraph token streaming intact
    )


def _ollama(cfg: TierConfig) -> BaseChatModel:
    from langchain_ollama import ChatOllama  # only needed when a tier uses Ollama

    return ChatOllama(
        model=cfg.model,
        base_url=cfg.base_url or OLLAMA_BASE_URL,
        temperature=cfg.temperature,
        reasoning=False,  # qwen3 "thinking" adds seconds per call and can break JSON output
        client_kwargs={"timeout": _REQUEST_TIMEOUT},
        callbacks=[LLM_CALL_LOGGER],
    )


@lru_cache(maxsize=None)
def _ollama_ready(base_url: str, model: str) -> bool:
    """True if the Ollama server answers and has the model pulled (checked once per process)."""
    try:
        tags = httpx.get(f"{base_url}/api/tags", timeout=2).json().get("models", [])
    except Exception:
        logger.warning("Ollama not reachable at %s — using fallback models.", base_url)
        return False
    if not any(t.get("name") == model or t.get("model") == model for t in tags):
        logger.warning("Ollama model %s is not pulled at %s — using fallback models.", model, base_url)
        return False
    return True


@lru_cache(maxsize=None)
def _models_for(tier: str) -> tuple[str, tuple[BaseChatModel, ...]]:
    """(provider of the primary, [primary, *fallbacks]) for a tier."""
    cfg = tier_config(tier)
    models: list[BaseChatModel] = []
    provider = cfg.provider
    retries = lambda is_last: _LAST_RESORT_RETRIES if is_last else 0  # noqa: E731
    if cfg.provider == "ollama":
        if _ollama_ready(cfg.base_url or OLLAMA_BASE_URL, cfg.model):
            models.append(_ollama(cfg))
        else:
            provider = "openai_compat"  # primary unavailable; fallbacks take over
    elif cfg.provider == "openai_compat":
        models.append(_openai_compat(cfg.model, cfg, retries(not cfg.fallbacks)))
    else:
        raise ValueError(f"Unknown {tier.upper()}_PROVIDER '{cfg.provider}' (use 'ollama' or 'openai_compat').")

    # Fallbacks always go through the OpenAI-compatible endpoint (FreeLLM by default).
    fb_cfg = TierConfig(provider="openai_compat", model="", temperature=cfg.temperature)
    models.extend(
        _openai_compat(m, fb_cfg, retries(i == len(cfg.fallbacks) - 1))
        for i, m in enumerate(cfg.fallbacks)
    )
    if not models:
        raise RuntimeError(f"No usable model for tier '{tier}': primary unavailable and no fallbacks set.")
    return provider, tuple(models)


def _chain(runnables: list[Runnable], role: str) -> Runnable:
    primary, *rest = runnables
    chain = primary.with_fallbacks(rest) if rest else primary
    # Tag with the role so the call logger (attached to each model) can print
    # "role=… asked=… served=…". Do NOT pass callbacks here: with_config(callbacks=…)
    # replaces LangGraph's streaming handler and the UI stops streaming tokens.
    return chain.with_config(tags=[f"role:{role}"])


# ── Public API (what the rest of the project uses) ────────────────────────────

def chat(role: str) -> Runnable:
    """Plain chat model for a role (with fallbacks). Supports .invoke and .stream."""
    _, models = _models_for(ROLE_TIER[role])
    return _chain(list(models), role)


def structured(role: str, schema) -> Runnable:
    """Chat model for a role that returns an instance of the given Pydantic schema."""
    _, models = _models_for(ROLE_TIER[role])
    return _chain([m.with_structured_output(schema) for m in models], role)


def with_tools(role: str, tools: list) -> Runnable:
    """Chat model for a role with tools bound, one tool call per turn."""
    provider, models = _models_for(ROLE_TIER[role])
    bound = []
    for i, m in enumerate(models):
        # ChatOllama rejects parallel_tool_calls; OpenAI-compatible APIs accept it.
        is_ollama = i == 0 and provider == "ollama"
        bound.append(m.bind_tools(tools) if is_ollama else m.bind_tools(tools, parallel_tool_calls=False))
    return _chain(bound, role)


# ── Streaming and truncation ──────────────────────────────────────────────────

# Shown to the user when a model stopped because it hit its output length limit.
TRUNCATION_NOTE = "\n\n_(This answer was cut off because the model reached its output length limit.)_"

# Yielded by stream_text() when a model failed after it had already streamed
# some text and the next model starts the answer over. The caller must clear
# whatever it has displayed so far.
STREAM_RESTART = object()


def was_truncated(message) -> bool:
    """True if the model stopped because of its output token limit, not because it finished."""
    meta = getattr(message, "response_metadata", None) or {}
    reason = meta.get("finish_reason") or meta.get("done_reason") or ""  # OpenAI-style / Ollama
    return str(reason).lower() in {"length", "max_tokens"}


def stream_text(role: str, prompt_input) -> Iterator[str | object]:
    """Stream a role's answer as text, falling back to the next model even mid-answer.

    LangChain's with_fallbacks only switches models if the error comes before the
    first chunk; after that the error is raised. Here, a failure part-way through
    yields STREAM_RESTART and the next model answers from the beginning.
    If the answer was cut off by the output limit, TRUNCATION_NOTE is yielded last.
    """
    _, models = _models_for(ROLE_TIER[role])
    for i, model in enumerate(models):
        is_last = i == len(models) - 1
        started = truncated = False
        try:
            for chunk in model.with_config(tags=[f"role:{role}"]).stream(prompt_input):
                truncated = truncated or was_truncated(chunk)
                if chunk.content:
                    started = True
                    yield chunk.content
            if truncated:
                yield TRUNCATION_NOTE
            return
        except Exception:
            if is_last:
                raise
            if started:
                logger.warning("role=%s failed mid-answer — restarting the answer with the next model", role)
                yield STREAM_RESTART


def tier_models(tier: str) -> list[tuple[str, BaseChatModel]]:
    """[(model name, model)] for a tier in fallback order, for callers that step through them
    themselves (evaluate.py's judge) instead of using with_fallbacks."""
    _, models = _models_for(tier)
    return [(getattr(m, "model_name", None) or getattr(m, "model", "?"), m) for m in models]


def describe() -> dict[str, str]:
    """Human-readable summary of what each tier resolves to (for logs / debugging)."""
    out = {}
    for tier in _DEFAULTS:
        cfg = tier_config(tier)
        out[tier] = f"{cfg.provider}:{cfg.model}" + (f" → fallbacks {list(cfg.fallbacks)}" if cfg.fallbacks else "")
    return out


# ── Embeddings ────────────────────────────────────────────────────────────────

# Keep this fixed for the lifetime of the vector store: changing it means
# existing Qdrant collections and the embedding cache no longer match.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "3072"))  # gemini-embedding-001 output size


def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        base_url=os.getenv("EMBEDDING_BASE_URL", FREELLM_BASE_URL),
        api_key=os.getenv("EMBEDDING_API_KEY", FREELLM_API_KEY),
        # Send raw text; tiktoken token IDs only work against OpenAI itself.
        check_embedding_ctx_length=False,
        chunk_size=100,  # texts per request
    )
