import json
import logging
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from backend.logging_setup import configure_logging

configure_logging()  # before backend imports so their startup logs are captured

from langchain_core.messages import AIMessageChunk, HumanMessage  # noqa: E402

from backend.btw_handler import handle_btw
from backend.llm_config import STREAM_RESTART, chat
from backend.paper_loader import load_arxiv, load_document, load_webpage
from backend.rag_graph import ANSWER_KIND, REWRITE_KIND, build_graph
from backend.reranker import warm_up as warm_up_reranker
from backend.vector_store import add_paper, list_papers

st.set_page_config(page_title="Papeer", page_icon="📚", layout="centered")


@st.cache_resource
def get_graph():
    import logging

    from backend.llm_config import describe

    for tier, desc in describe().items():
        logging.getLogger("backend.startup").info("MODELS    %-9s %s", tier, desc)
    warm_up_reranker()  # load once at startup instead of on the first question
    return build_graph()


SESSIONS_FILE = Path("sessions.json")
_rename_llm = chat("utility")


def load_sessions() -> dict:
    try:
        return json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


_logger = logging.getLogger("papeer.app")


def _flash(section: str, kind: str, msg: str) -> None:
    """Queue a sidebar message that survives the st.rerun() after loading documents.

    Each loader calls st.rerun() to refresh "Loaded Documents", which would
    otherwise wipe the success/error message before the user could read it.
    """
    st.session_state.setdefault(f"load_messages_{section}", []).append((kind, msg))


def _show_flash(section: str) -> None:
    for kind, msg in st.session_state.pop(f"load_messages_{section}", []):
        getattr(st, kind)(msg)


def save_sessions(sessions_meta: dict) -> None:
    SESSIONS_FILE.write_text(json.dumps(sessions_meta, indent=2), encoding="utf-8")


def _serialize_state(values: dict) -> dict:
    out = {}
    for k, v in values.items():
        if k == "messages":
            out[k] = [
                {
                    "type": type(m).__name__,
                    "content": (
                        m.content[:300]
                        if isinstance(m.content, str)
                        else repr(m.content)[:300]
                    ),
                }
                for m in (v or [])
            ]
        elif k == "retrieved_docs":
            out[k] = [
                {"content": d.page_content[:300], "metadata": d.metadata}
                for d in (v or [])
            ]
        else:
            out[k] = v
    return out


def generate_session_name(first_message: str) -> str:
    try:
        response = _rename_llm.invoke(
            [
                {
                    "role": "system",
                    "content": (
                        "Generate a concise 3-5 word title for a research chat session "
                        "based on the user's first message. Return only the title, "
                        "no punctuation at the end, no quotes."
                    ),
                },
                {"role": "user", "content": first_message[:500]},
            ]
        )
        return response.content.strip()
    except Exception:
        return "New Session"


def maybe_rename_session(session_id: str, first_message: str) -> None:
    if st.session_state.sessions_meta.get(session_id, {}).get("is_named"):
        return
    name = generate_session_name(first_message)
    st.session_state.sessions_meta[session_id]["name"] = name
    st.session_state.sessions_meta[session_id]["is_named"] = True
    save_sessions(st.session_state.sessions_meta)


def create_session() -> str:
    sid = str(uuid.uuid4())
    st.session_state.sessions_meta[sid] = {
        "id": sid,
        "name": "New Session",
        "created_at": datetime.now().isoformat(),
        "is_named": False,
    }
    save_sessions(st.session_state.sessions_meta)
    st.session_state.chats[sid] = []
    st.session_state.turns[sid] = 0
    return sid


def _is_chat_message(msg) -> bool:
    """True for messages the user actually exchanged; False for the graph's internal ones."""
    kind = (getattr(msg, "response_metadata", None) or {}).get("kind")
    type_name = type(msg).__name__
    if type_name == "HumanMessage":
        return kind != REWRITE_KIND
    if type_name not in ("AIMessage", "AIMessageChunk"):
        return False  # tool results
    if kind:
        return kind == ANSWER_KIND
    # Sessions saved before answers were marked: drop the agent's internal messages.
    content = msg.content if isinstance(msg.content, str) else ""
    return bool(content.strip()) and not getattr(msg, "tool_calls", None) and content.strip() != "DONE" \
        and not content.startswith("Retrieval limit reached")


def render_sources(sources: list[dict]) -> None:
    """The numbered sources behind an answer's [n] citations."""
    if not sources:
        return
    with st.expander(f"📚 Sources ({len(sources)})", expanded=False):
        for s in sources:
            where = f"[{s['url']}]({s['url']})" if s.get("url") else (
                f"p. {s['page']}" if s.get("page") else "")
            st.markdown(f"**[{s['n']}] {s['title']}** {('— ' + where) if where else ''}")
            st.caption(s.get("excerpt", "") + "…")


def load_session_chats(session_id: str) -> list[dict]:
    config = {"configurable": {"thread_id": session_id}}
    try:
        state = graph.get_state(config)
        if not state or not state.values:
            return []
        chats = []
        turn = 0
        for msg in state.values.get("messages", []):
            if not _is_chat_message(msg):  # agent tool calls, "DONE", rewritten queries, ...
                continue
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            if type(msg).__name__ == "HumanMessage":
                chats.append({"role": "user", "content": content})
            else:
                turn += 1
                chats.append({"role": "assistant", "content": content, "turn": turn, "graph_state": {},
                              "sources": (msg.response_metadata or {}).get("sources") or []})
        return chats
    except Exception:
        return []


def switch_session(session_id: str) -> None:
    st.session_state.active_session_id = session_id
    if session_id not in st.session_state.chats:
        st.session_state.chats[session_id] = load_session_chats(session_id)
    if session_id not in st.session_state.turns:
        turn_count = sum(1 for m in st.session_state.chats[session_id] if m["role"] == "assistant")
        st.session_state.turns[session_id] = turn_count


graph = get_graph()

# ── Bootstrap ──────────────────────────────────────────────────────────────────
if "sessions_meta" not in st.session_state:
    st.session_state.sessions_meta = load_sessions()
if "chats" not in st.session_state:
    st.session_state.chats = {}
if "turns" not in st.session_state:
    st.session_state.turns = {}
if "active_session_id" not in st.session_state:
    if st.session_state.sessions_meta:
        latest = max(
            st.session_state.sessions_meta.values(),
            key=lambda s: s["created_at"],
        )
        switch_session(latest["id"])
    else:
        sid = create_session()
        st.session_state.active_session_id = sid

active_sid = st.session_state.active_session_id

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    if st.button("+ New Chat", use_container_width=True):
        new_sid = create_session()
        st.session_state.active_session_id = new_sid
        active_sid = new_sid
        st.rerun()
    st.divider()
    st.markdown("## 💬 Sessions")

    sorted_sessions = sorted(
        st.session_state.sessions_meta.values(),
        key=lambda s: s["created_at"],
        reverse=True,
    )
    for session in sorted_sessions:
        sid = session["id"]
        is_active = sid == st.session_state.active_session_id
        btn_type = "primary" if is_active else "secondary"
        if st.button(
            session["name"],
            key=f"sess_{sid}",
            use_container_width=True,
            type=btn_type,
        ):
            if not is_active:
                switch_session(sid)
                st.rerun()

    st.divider()
    st.markdown("## 📄 Documents")

    # ── Section 1: File upload ─────────────────────────────────────────────────
    # Files are indexed as soon as they are dropped in — no extra button to miss.
    st.markdown("**Upload Files**")
    uploaded_files = st.file_uploader(
        "PDF, TXT, or Markdown",
        type=["pdf", "txt", "md", "markdown"],
        accept_multiple_files=True,
        key=f"uploader_{active_sid}",
        label_visibility="collapsed",
    )
    # Each upload is tried once (keyed by Streamlit's per-upload file_id), so a
    # failed file is not retried on every rerun; remove and re-add it to retry.
    attempted = st.session_state.setdefault(f"attempted_uploads_{active_sid}", set())
    pending = [f for f in uploaded_files or [] if f.file_id not in attempted]
    if pending:
        try:
            already = set(list_papers(active_sid))
        except Exception:
            already = set()
        with st.spinner(f"Indexing {len(pending)} file(s)…"):
            for f in pending:
                attempted.add(f.file_id)
                title = Path(f.name).stem
                if title in already:
                    _flash("upload", "info", f"Already loaded: {f.name}")
                    continue
                tmp_path = None
                try:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(f.name).suffix) as tmp:
                        tmp.write(f.getvalue())
                        tmp_path = tmp.name
                    docs = load_document(tmp_path)
                    for doc in docs:
                        doc.metadata["title"] = title
                    add_paper(docs, active_sid)
                    _flash("upload", "success", f"Added: {f.name} ({len(docs)} chunks)")
                except Exception as e:
                    _logger.exception("Failed to load file %s", f.name)
                    _flash("upload", "error", f"Failed: {f.name} — {e}. Remove it and upload again to retry.")
                finally:
                    if tmp_path:
                        Path(tmp_path).unlink(missing_ok=True)
        st.rerun()  # refresh "Loaded Documents"
    _show_flash("upload")

    # ── Section 2: Web URL loader ──────────────────────────────────────────────
    st.markdown("**Web Pages**")
    url_input = st.text_area(
        "URLs (one per line)",
        key=f"url_area_{active_sid}",
        height=80,
        label_visibility="collapsed",
        placeholder="https://example.com/paper",
    )
    if st.button("Load URLs", use_container_width=True, key="btn_load_urls"):
        urls = [u.strip() for u in url_input.splitlines() if u.strip()]
        if urls:
            with st.spinner("Loading web pages…"):
                for url in urls:
                    try:
                        docs = load_webpage(url)
                        add_paper(docs, active_sid)
                        _flash("urls", "success", f"Loaded: {url[:60]}")
                    except Exception as e:
                        _logger.exception("Failed to load URL %s", url)
                        _flash("urls", "error", f"Failed: {url[:60]} — {e}")
            st.rerun()
        else:
            st.warning("Enter at least one URL.")
    _show_flash("urls")

    # ── Section 3: ArXiv loader ────────────────────────────────────────────────
    st.markdown("**ArXiv Papers**")
    arxiv_title = st.text_input(
        "Paper title or ArXiv ID",
        key=f"arxiv_input_{active_sid}",
        label_visibility="collapsed",
        placeholder="1706.03762  or  Attention Is All You Need",
    )
    if st.button("Load ArXiv Paper", use_container_width=True, key="btn_load_arxiv"):
        if arxiv_title.strip():
            with st.spinner("Loading from ArXiv…"):
                try:
                    docs = load_arxiv(arxiv_title.strip())
                    add_paper(docs, active_sid)
                    loaded_title = docs[0].metadata.get("title") if docs else arxiv_title.strip()
                    _flash("arxiv", "success", f"Loaded: {loaded_title}")
                except Exception as e:
                    _logger.exception("Failed to load arXiv paper %s", arxiv_title)
                    _flash("arxiv", "error", f"Failed: {e}")
            st.rerun()
        else:
            st.warning("Enter a paper title or ArXiv ID.")
    _show_flash("arxiv")

    # ── Loaded Documents list ──────────────────────────────────────────────────
    st.divider()
    st.markdown("### Loaded Documents")
    try:
        doc_titles = list_papers(active_sid)
    except Exception:
        doc_titles = None
    if doc_titles is None:
        st.caption("Could not load document list — try refreshing.")
    elif doc_titles:
        for title in doc_titles:
            st.markdown(f"- {title}")
    else:
        st.caption("No documents loaded yet.")

# ── Page header ────────────────────────────────────────────────────────────────
st.title("📚 Papeer — Research Paper Assistant")
st.markdown(
    "🔍 **Ask questions** from your uploaded papers &nbsp;·&nbsp; "
    "✅ **Verify claims** against recent literature &nbsp;·&nbsp; "
    "🌐 **Search the web** for the latest findings\n\n"
    "> Upload documents in the sidebar and start chatting below."
)
st.divider()

# ── Chat display ───────────────────────────────────────────────────────────────
for msg in st.session_state.chats.get(active_sid, []):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_sources(msg.get("sources") or [])
            with st.expander(f"📊 Graph state · turn {msg['turn']}", expanded=False):
                st.json(msg["graph_state"])

# ── Chat input ─────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask about your papers, verify a claim, or search the web…"):
    is_btw = prompt.strip().lower().startswith("/btw")

    if is_btw:
        query = prompt.strip()[4:].strip()

        with st.chat_message("user"):
            st.markdown(prompt)
            st.caption("Side channel — not saved to session history.")

        with st.chat_message("assistant"):
            if not query:
                st.markdown("Please add a question after `/btw`, e.g. `/btw What is attention?`")
            else:
                placeholder = st.empty()
                response_text = ""
                for chunk in handle_btw(query):
                    if chunk is STREAM_RESTART:  # model failed mid-answer; next model starts over
                        response_text = ""
                        continue
                    response_text += chunk
                    placeholder.markdown(response_text + "▌")
                placeholder.markdown(response_text)
            st.caption("Side channel — not saved to session history.")

    else:
        if active_sid not in st.session_state.chats:
            st.session_state.chats[active_sid] = []
        if active_sid not in st.session_state.turns:
            st.session_state.turns[active_sid] = 0

        is_first_message = len(st.session_state.chats[active_sid]) == 0

        with st.chat_message("user"):
            st.markdown(prompt)
        st.session_state.chats[active_sid].append({"role": "user", "content": prompt})
        st.session_state.turns[active_sid] += 1
        current_turn = st.session_state.turns[active_sid]

        if is_first_message:
            maybe_rename_session(active_sid, prompt)

        input_state = {
            "messages": [HumanMessage(content=prompt)],
            "session_id": active_sid,
            "query": prompt,
            "route": None,
            "retrieved_docs": [],
            "retrieval_attempts": 0,
            "claim_verdict": None,
            "claim_source": None,
            "superseding_papers": [],
            "answer": None,
            "is_relevant": None,
            "rewrite_count": 0,
        }
        config = {"configurable": {"thread_id": active_sid}}

        with st.chat_message("assistant"):
            placeholder = st.empty()
            response_text = ""
            current_run = None

            for chunk, metadata in graph.stream(input_state, config, stream_mode="messages"):
                # Only token chunks: "messages" mode also emits the complete AIMessage that
                # generate_answer adds to state, which would print the answer a second time.
                # (If the model did not stream, the fallback below shows the final answer.)
                if (
                    metadata.get("langgraph_node") == "generate_answer"
                    and isinstance(chunk, AIMessageChunk)
                    and chunk.content
                ):
                    # generate_answer makes one generator call, so chunks from a new run
                    # mean the model failed mid-answer and a fallback model started over.
                    if chunk.id != current_run:
                        current_run = chunk.id
                        response_text = ""
                    response_text += chunk.content
                    placeholder.markdown(response_text + "▌")

            # The saved answer is authoritative: it is the fallback model's full answer
            # and includes the note if the answer was cut off at the length limit.
            final_answer = graph.get_state(config).values.get("answer")
            response_text = final_answer or response_text or "No response generated."

            placeholder.markdown(response_text)

            final_values = graph.get_state(config).values
            state_snapshot = _serialize_state(final_values)
            sources = final_values.get("sources") or []
            render_sources(sources)

            with st.expander(f"📊 Graph state · turn {current_turn}", expanded=False):
                st.json(state_snapshot)

        st.session_state.chats[active_sid].append(
            {
                "role": "assistant",
                "content": response_text,
                "graph_state": state_snapshot,
                "turn": current_turn,
                "sources": sources,
            }
        )

        if is_first_message:
            st.rerun()
