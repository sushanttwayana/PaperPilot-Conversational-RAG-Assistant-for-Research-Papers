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

    <TIER>_PROVIDER            "bedrock", "ollama" or "openai_compat" (FreeLLM)
    <TIER>_MODEL               model name
    <TIER>_BASE_URL            optional; defaults per provider (see below)
    <TIER>_API_KEY             optional; openai_compat defaults to FREELLM_API_KEY
    <TIER>_FALLBACKS           comma list of models tried in order when the primary errors
                               (rate limit, provider down, Ollama unreachable);
                               "bedrock:<model>" = Bedrock, a bare name = FreeLLM
    <TIER>_SERVICE_TIER        Bedrock only: "flex" (half price, slower) or empty

Provider defaults:
    ollama          base URL = OLLAMA_BASE_URL   (default http://localhost:11434)
    openai_compat   base URL = FREELLM_BASE_URL, key = FREELLM_API_KEY
    bedrock         base URL = https://bedrock-mantle.<AWS_REGION>.api.aws/v1,
                    key = AWS_BEARER_TOKEN_BEDROCK; spend capped by MONTHLY_LIMIT_USD
"""

import fcntl
import json
import logging
import os
import threading
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, field
from functools import lru_cache

import httpx
from dotenv import load_dotenv
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from backend.logging_setup import LLM_CALL_LOGGER

load_dotenv()
logger = logging.getLogger(__name__)

# ── Endpoints ─────────────────────────────────────────────────────────────────

# FreeLLM (free tiers behind one OpenAI-compatible router). Since 23 Dec 2026 no chat tier
# uses it by default (rate limits made evaluation runs take up to 21 h and pushed latency
# up); the embeddings still do, because changing the embedding model invalidates every
# Qdrant collection and the embedding cache. The old free-tier defaults are kept,
# commented out, in _DEFAULTS below.
# FREELLM_BASE_URL = os.environ["FREELLM_BASE_URL"]  # e.g. http://localhost:31415/v1
# FREELLM_API_KEY = os.environ["FREELLM_API_KEY"]
FREELLM_BASE_URL = os.getenv("FREELLM_BASE_URL", "http://localhost:31415/v1")
FREELLM_API_KEY = os.getenv("FREELLM_API_KEY", "")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Amazon Bedrock through its OpenAI-compatible endpoint ("bedrock-mantle"). Paid, so
# every call is priced and capped (see _SpendTracker). The key is a Bedrock API key.
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_BASE_URL = os.getenv("BEDROCK_BASE_URL", f"https://bedrock-mantle.{AWS_REGION}.api.aws/v1")
BEDROCK_API_KEY = os.getenv("AWS_BEARER_TOKEN_BEDROCK", "")

# ── Roles → tiers ─────────────────────────────────────────────────────────────

ROLE_TIER = {
    "router": "router",     # retrieve / verify_claim / direct_answer
    # are the retrieved chunks relevant? (yes/no). On the generator tier since 23 Dec 2026:
    # on the 37 stored phase-3 contexts, gpt-oss-120b (Bedrock) judged 37/37 right in
    # 1.6 s per call; local qwen3:8b 34/37 in 5.9 s; gpt-oss-20b 34/37, rejecting two
    # answerable questions. It was the slowest step of the pipeline.
    # "relevancy": "fast",
    "relevancy": "generator",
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
    service_tier: str | None = None  # Bedrock: "flex" = half price, slower; None = default tier


# ── Defaults (since 23 Dec 2026): Amazon Bedrock ─────────────────────────────
# Same model families as before (gpt-oss-20b / gpt-oss-120b), served by Bedrock instead
# of FreeLLM's free tiers, so no rate-limit waits and steadier latency. The fast tier
# stays on local Ollama (free, ~1 s) and falls back to Bedrock.
# Judge: ONE model for every metric of a run, no fallbacks. Mixing judges made runs
# incomparable (phase 3: 51% / 45% / 4% across three models). Kimi K2.5 was chosen over
# Gemma 4 31B (not offered on this endpoint), MiniMax M2.5 (timed out on Flex, 9 s per
# call) and Nemotron 3 Super (weaker agreement with human ratings); it is a different
# family from the gpt-oss generator. Flex tier: half price; evaluations run in the
# background, so the extra latency does not matter.
# Fallback entries may name a provider: "bedrock:<model>", "freellm:<model>"; a bare name
# means FreeLLM (backward compatible with the old defaults).
_DEFAULTS = {
    "router": TierConfig(
        provider="bedrock",
        model="openai.gpt-oss-20b",
        temperature=0.0,
        fallbacks=("bedrock:openai.gpt-oss-120b",),
    ),
    "fast": TierConfig(
        provider="ollama",
        model="qwen3:8b",
        temperature=0.0,
        fallbacks=("bedrock:openai.gpt-oss-20b",),
    ),
    "generator": TierConfig(
        provider="bedrock",
        model="openai.gpt-oss-120b",
        temperature=0.2,
        fallbacks=("bedrock:openai.gpt-oss-20b",),
    ),
    "judge": TierConfig(
        provider="bedrock",
        model="moonshotai.kimi-k2.5",
        temperature=0.0,
        service_tier="flex",
    ),
}

# ── Previous defaults: FreeLLM free tiers (kept for reuse; set the env vars or swap blocks) ──
# Defaults chosen from measured routing/relevancy accuracy, latency and
# free-tier availability. Override any of them through env vars.
# Free-tier models go in and out of per-minute cooldowns, so every user-facing
# tier ends with FreeLLM's own "auto" router, which picks whichever provider is
# healthy at that moment.
# To use Groq's free gpt-oss-120b first and Bedrock only when it is rate-limited:
#   GENERATOR_PROVIDER=openai_compat GENERATOR_MODEL=gpt-oss-120b
#   GENERATOR_FALLBACKS=bedrock:openai.gpt-oss-120b
# _DEFAULTS = {
#     "router": TierConfig(
#         provider="openai_compat",
#         model="gpt-oss-20b",
#         temperature=0.0,
#         fallbacks=("gpt-oss-120b", "auto:fast"),
#     ),
#     "fast": TierConfig(
#         provider="ollama",
#         model="qwen3:8b",
#         temperature=0.0,
#         fallbacks=("gpt-oss-20b", "auto:fast"),
#     ),
#     "generator": TierConfig(
#         provider="openai_compat",
#         model="gpt-oss-120b",
#         temperature=0.2,
#         fallbacks=("gemini-3.8-flash", "auto:smart"),
#     ),
#     # Judge for evaluate.py (test grading and test-question generation).
#     # None of these is a gpt-oss or Gemini model, so the judge never grades answers
#     # written by its own model family. nemotron-3-super-120b is primary because it can
#     # carry a full run: in testing, nemotron-3-ultra-550b (the larger sibling) went into
#     # 4-10 minute cooldowns after ~140 calls, so it is the first fallback instead.
#     # The fallbacks are visible, not silent: evaluate.py records which model judged
#     # every metric, and `--strict-judge` refuses to use anything but the primary.
#     # llama-4-scout is served by Cloudflare: a separate free quota when the others cool down.
#     "judge": TierConfig(
#         provider="openai_compat",
#         model="nemotron-3-super-120b",
#         temperature=0.0,
#         fallbacks=("nemotron-3-ultra-550b", "llama-4-scout", "qwen3.5-397b"),
#     ),
# }

# FreeLLM answers a 429 with Retry-After (often ~60 s) and the OpenAI client
# sleeps for it before retrying. So every model except the last in a chain gets
# 0 retries — a rate-limited model hands over to the next one instantly — and
# only the last resort retries, since waiting is then the only option left.
_REQUEST_TIMEOUT = 90
_FLEX_TIMEOUT = 300
_LAST_RESORT_RETRIES = 2


# ── Bedrock spend tracking and cap ────────────────────────────────────────────
# USD per 1M tokens (input, output), us-east-1, default tier, as found on 23 Dec 2026.
# CHECK THEM against the Bedrock price list before relying on the totals. Flex = 50%.
BEDROCK_PRICES = {
    "openai.gpt-oss-120b": (0.15, 0.60),
    "openai.gpt-oss-20b": (0.07, 0.30),
    "moonshotai.kimi-k2.5": (0.60, 3.00),
}
FLEX_DISCOUNT = 0.5
MONTHLY_LIMIT_USD = float(os.getenv("MONTHLY_LIMIT_USD", "25"))
SPEND_FILE = Path(os.getenv("LLM_SPEND_FILE", "logs/llm_spend.json"))


class SpendLimitReached(RuntimeError):
    pass


class _SpendTracker(BaseCallbackHandler):
    """Estimated Bedrock spend per month (logs/llm_spend.json) and a hard monthly cap.

    The cap is checked before each Bedrock call; once this month's estimate reaches
    MONTHLY_LIMIT_USD every Bedrock call raises SpendLimitReached. Unknown models are
    refused, so nothing runs unpriced. Thread-safe (evaluate.py grades in threads).
    """

    raise_error = True  # LangChain swallows callback errors unless this is set

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.session_usd = 0.0
        self.session_by_model: dict[str, float] = {}

    @staticmethod
    def _month() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def _load(self) -> dict:
        try:
            return json.loads(SPEND_FILE.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    def month_usd(self) -> float:
        return float(self._load().get(self._month(), 0.0))

    def on_chat_model_start(self, serialized: dict, messages: list, **kwargs) -> None:
        params = kwargs.get("invocation_params") or {}
        model = params.get("model") or params.get("model_name") or "?"
        if model not in BEDROCK_PRICES:
            raise SpendLimitReached(f"No price for Bedrock model {model!r}: add it to BEDROCK_PRICES.")
        spent = self.month_usd()
        if spent >= MONTHLY_LIMIT_USD:
            raise SpendLimitReached(f"Bedrock spend this month is ${spent:.2f}, at the "
                                    f"MONTHLY_LIMIT_USD cap of ${MONTHLY_LIMIT_USD:.2f}.")

    def on_llm_end(self, response, **kwargs) -> None:
        try:
            msg = response.generations[0][0].message
            meta = msg.response_metadata or {}
            model = meta.get("model_name") or meta.get("model") or ""
            model = next((m for m in BEDROCK_PRICES if model.startswith(m)), model)
            um = getattr(msg, "usage_metadata", None) or {}
            price_in, price_out = BEDROCK_PRICES[model]
            cost = (um.get("input_tokens", 0) * price_in + um.get("output_tokens", 0) * price_out) / 1e6
            if meta.get("service_tier") == "flex":
                cost *= FLEX_DISCOUNT
        except Exception:
            return  # never fail a call because the cost could not be read
        with self._lock:
            self.session_usd += cost
            self.session_by_model[model] = self.session_by_model.get(model, 0.0) + cost
            SPEND_FILE.parent.mkdir(parents=True, exist_ok=True)
            # An OS file lock, not only the thread lock: two processes (an evaluation and the
            # app, or two scripts) updating the file at once lost each other's spend.
            with open(SPEND_FILE.with_suffix(".lock"), "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = self._load()
                data[self._month()] = round(float(data.get(self._month(), 0.0)) + cost, 6)
                SPEND_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


SPEND_TRACKER = _SpendTracker()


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
        service_tier=os.getenv(f"{p}_SERVICE_TIER", d.service_tier) or None,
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


def _patch_usage_nulls() -> None:
    """Work around a langchain-openai 1.2 bug seen with Bedrock's Flex tier.

    Bedrock answers `"prompt_tokens_details": {"cached_tokens": null}`. For a "flex" (or
    "priority") response, langchain-openai then computes `input_tokens - None` and the
    call fails with a TypeError, although the model answered. Replace null token details
    with 0 before langchain-openai reads them (covers both invoke and streaming).
    """
    import langchain_openai.chat_models.base as lc_base

    original = lc_base._create_usage_metadata
    if getattr(original, "_null_safe", False):
        return

    def null_safe(oai_token_usage: dict, service_tier: str | None = None):
        usage = dict(oai_token_usage or {})
        for key, needed in (("prompt_tokens_details", "cached_tokens"),
                            ("completion_tokens_details", "reasoning_tokens")):
            details = {k: (0 if v is None else v) for k, v in (usage.get(key) or {}).items()}
            details.setdefault(needed, 0)  # Bedrock may omit the details block entirely
            usage[key] = details
        return original(usage, service_tier)

    null_safe._null_safe = True
    lc_base._create_usage_metadata = null_safe


_patch_usage_nulls()


def _bedrock(model: str, cfg: TierConfig, max_retries: int) -> ChatOpenAI:
    if not (cfg.api_key or BEDROCK_API_KEY):
        raise RuntimeError("A Bedrock model is configured but AWS_BEARER_TOKEN_BEDROCK is not set in .env.")
    extra = {"service_tier": cfg.service_tier} if cfg.service_tier else {}
    return ChatOpenAI(
        model=model,
        temperature=cfg.temperature,
        base_url=cfg.base_url or BEDROCK_BASE_URL,
        api_key=cfg.api_key or BEDROCK_API_KEY,
        # Flex requests queue behind default traffic: give them longer.
        timeout=_FLEX_TIMEOUT if cfg.service_tier == "flex" else _REQUEST_TIMEOUT,
        max_retries=max(max_retries, 2),  # paid tier: transient 5xx/throttling, retrying is cheap
        callbacks=[LLM_CALL_LOGGER, SPEND_TRACKER],
        **extra,
    )


def _is_bedrock(model) -> bool:
    return "bedrock" in str(getattr(model, "openai_api_base", "") or "")


def _fallback(spec: str, cfg: TierConfig, max_retries: int) -> ChatOpenAI:
    """A fallback entry: "bedrock:<model>", "freellm:<model>", or a bare FreeLLM model name.
    (FreeLLM's own names may contain a colon, e.g. "auto:fast", so only known prefixes count.)"""
    provider, _, name = spec.partition(":")
    if provider == "bedrock":
        return _bedrock(name, TierConfig(provider="bedrock", model=name, temperature=cfg.temperature,
                                         service_tier=cfg.service_tier), max_retries)
    model = name if provider == "freellm" else spec
    return _openai_compat(model, TierConfig(provider="openai_compat", model=model,
                                            temperature=cfg.temperature), max_retries)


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
    elif cfg.provider == "bedrock":
        models.append(_bedrock(cfg.model, cfg, retries(not cfg.fallbacks)))
    else:
        raise ValueError(f"Unknown {tier.upper()}_PROVIDER '{cfg.provider}' "
                         "(use 'bedrock', 'ollama' or 'openai_compat').")

    # Fallbacks: "bedrock:<model>" goes to Bedrock, anything else to FreeLLM.
    models.extend(
        _fallback(m, cfg, retries(i == len(cfg.fallbacks) - 1))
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
    # Bedrock's gpt-oss ignores response_format json_schema (returns '**{...}', which fails
    # to parse) but its tool calls are reliable, so structured output goes through a tool there.
    return _chain([m.with_structured_output(schema, method="function_calling") if _is_bedrock(m)
                   else m.with_structured_output(schema) for m in models], role)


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
        out[tier] = (f"{cfg.provider}:{cfg.model}" + (f" [{cfg.service_tier}]" if cfg.service_tier else "")
                     + (f" → fallbacks {list(cfg.fallbacks)}" if cfg.fallbacks else ""))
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
