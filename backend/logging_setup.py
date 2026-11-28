"""Backend logging: what the RAG pipeline is doing and which model served each call.

Call configure_logging() once at startup (app.py does). Output goes to the
terminal and to logs/papeer.log (rotated). Env vars:

    LOG_LEVEL     INFO (default) or DEBUG for more detail
    LOG_FILE      default logs/papeer.log; set to "" to disable the file

Every LLM call is logged by LLMCallLogger, e.g.

    LLM ✓ role=router   asked=gpt-oss-20b   served=openai/gpt-oss-20b   0.6s  tokens 812→9
    LLM ✗ role=generator asked=gpt-oss-120b RateLimitError — trying next fallback
"""

import logging
import os
import time
import warnings
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

_CONFIGURED = False


def configure_logging() -> None:
    """Idempotent — Streamlit re-runs app.py on every interaction."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    os.environ.setdefault("USER_AGENT", "papeer-rag")  # silences a langchain_community warning
    # Harmless: langchain-openai's structured-output responses trip a pydantic serializer warning.
    warnings.filterwarnings("ignore", message="Pydantic serializer warnings")

    level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-5s [%(name)s] %(message)s", datefmt="%H:%M:%S")

    root = logging.getLogger("backend")  # only our modules; library noise stays out
    root.setLevel(level)
    root.propagate = False

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    log_file = os.getenv("LOG_FILE", "logs/papeer.log")
    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)


class LLMCallLogger(BaseCallbackHandler):
    """Logs every chat-model call: role, requested model, model that actually answered, latency."""

    def __init__(self) -> None:
        self._log = logging.getLogger("backend.llm")
        self._runs: dict[UUID, tuple[float, str, str]] = {}

    @staticmethod
    def _role(tags: list[str] | None) -> str:
        for t in tags or []:
            if t.startswith("role:"):
                return t[5:]
        return "?"

    def on_chat_model_start(self, serialized: dict, messages: list, *, run_id: UUID,
                            tags: list[str] | None = None, **kwargs: Any) -> None:
        params = kwargs.get("invocation_params") or {}
        asked = (params.get("model") or params.get("model_name")
                 or (kwargs.get("metadata") or {}).get("ls_model_name")  # ChatOllama
                 or "?")
        self._runs[run_id] = (time.perf_counter(), self._role(tags), asked)
        if self._log.isEnabledFor(logging.DEBUG):
            last = messages[0][-1].content if messages and messages[0] else ""
            self._log.debug("LLM → role=%s asked=%s last message: %.300s", self._role(tags), asked, last)

    def on_llm_end(self, response: Any, *, run_id: UUID, **kwargs: Any) -> None:
        start, role, asked = self._runs.pop(run_id, (time.perf_counter(), "?", "?"))
        served, usage, tool_calls, truncated = asked, "", "", False
        try:
            msg = response.generations[0][0].message
            meta = msg.response_metadata or {}
            reason = meta.get("finish_reason") or meta.get("done_reason") or ""  # OpenAI-style / Ollama
            truncated = str(reason).lower() in {"length", "max_tokens"}
            served = meta.get("model_name") or meta.get("model") or asked
            um = getattr(msg, "usage_metadata", None) or {}
            if um:
                usage = f" tokens {um.get('input_tokens', '?')}→{um.get('output_tokens', '?')}"
            if getattr(msg, "tool_calls", None):
                tool_calls = " tool_calls=" + ",".join(c["name"] for c in msg.tool_calls)
        except Exception:
            pass
        self._log.info("LLM ✓ role=%-9s asked=%-18s served=%-30s %.1fs%s%s",
                       role, asked, served, time.perf_counter() - start, usage, tool_calls)
        if truncated:
            self._log.warning("LLM ✂ role=%-9s served=%s stopped at its output token limit — answer is cut off",
                              role, served)

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        start, role, asked = self._runs.pop(run_id, (time.perf_counter(), "?", "?"))
        self._log.warning("LLM ✗ role=%-9s asked=%-18s %s after %.1fs — trying next fallback if any: %.200s",
                          role, asked, type(error).__name__, time.perf_counter() - start, str(error))


LLM_CALL_LOGGER = LLMCallLogger()
