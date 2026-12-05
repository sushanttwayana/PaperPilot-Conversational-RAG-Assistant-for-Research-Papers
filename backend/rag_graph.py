import logging
import os
import re
import sqlite3
import warnings
from typing import Annotated

warnings.filterwarnings("ignore", message="The default value of `allowed_objects`")

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, MessagesState, StateGraph
from langgraph.prebuilt import InjectedState, ToolNode, tools_condition
from langgraph.types import Command
from pydantic import BaseModel, Field
from tavily import TavilyClient

from backend.llm_config import TRUNCATION_NOTE, chat, structured, was_truncated, with_tools
from backend.reranker import RERANKER_ENABLED, rerank
from backend.models import ClaimVerificationResult, RelevancyDecision, RouterDecision
from backend.vector_store import paper_overviews
from backend.vector_store import search as vs_search

load_dotenv()
logger = logging.getLogger(__name__)

# Each node uses the model tier suited to its job — see backend/llm_config.py.
generator_llm = chat("generator")

# ── State ─────────────────────────────────────────────────────────────────────

class RAGState(MessagesState):
    session_id: str
    query: str
    route: str | None
    retrieved_docs: list[Document]
    retrieval_attempts: int
    claim_verdict: str | None
    claim_source: str | None
    superseding_papers: list[dict] | None
    answer: str | None
    is_relevant: bool | None
    rewrite_count: int
    papers_overview: str | None  # titles + opening excerpts, set by the router
    user_question: str | None  # the question as the user typed it; a query rewrite only changes `query`
    sources: list[dict] | None  # numbered sources behind the answer's [n] citations (for the UI)


# ── Router ────────────────────────────────────────────────────────────────────

ROUTER_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a routing assistant for a research paper Q&A system. "
        "Classify the user query into exactly one of three categories:\n\n"
        "  retrieve — Use this for TWO types of questions:\n"
        "    (a) Questions about the content of uploaded research papers "
        "(e.g. methods, results, conclusions, authors).\n"
        "    (b) Questions that require live or current information that cannot be "
        "answered from general knowledge alone — such as current events, today's weather, "
        "live prices, recent news, or anything where the answer changes over time "
        "(e.g. 'Who is the current president?', 'What is the price of gold today?', "
        "'What is the weather in Kathmandu?').\n"
        "  verify_claim — The user wants to check whether a specific claim or finding "
        "from a paper is still accurate or has been superseded.\n"
        "  direct_answer — A stable general knowledge question answerable from training data "
        "with no retrieval needed (e.g. 'What is softmax?', 'Who invented the transformer?', "
        "'Explain backpropagation.').\n\n"
        "Papers currently uploaded in this session (title: opening excerpt):\n{papers}\n\n"
        "If the question mentions a product, system, method, dataset, person or term that "
        "appears in or relates to these papers' subject, refers to 'the agent', 'the system', "
        "'the paper', 'the report', 'the project' or 'the authors', or would naturally be "
        "answered from these papers, choose retrieve — even if you think you know the answer. "
        "Use direct_answer only for generic textbook knowledge unrelated to the papers' "
        "specific subject.\n\n"
        "When in doubt between retrieve and direct_answer, prefer retrieve.\n\n"
        "Return only the route field.",
    ),
    ("human", "{query}"),
])

router_chain = ROUTER_PROMPT | structured("router", RouterDecision)


def _papers_block(session_id: str | None) -> str:
    """Title + opening excerpt of each uploaded paper, so the router knows what they cover."""
    try:
        overviews = paper_overviews(session_id) if session_id else []
    except Exception as exc:  # routing must not fail because Qdrant is briefly unavailable
        logger.warning("Could not load paper overviews for routing: %s", exc)
        overviews = []
    if not overviews:
        return "(none uploaded)"
    return "\n".join(f"- {title}: \"{excerpt}...\"" for title, excerpt in overviews)


def router_node(state: RAGState) -> dict:
    query = state["messages"][-1].content
    papers = _papers_block(state.get("session_id"))  # fetched once per question, reused by the agent
    decision: RouterDecision = router_chain.invoke({"query": query, "papers": papers})
    logger.info("ROUTER    route=%s  query=%.120s", decision.route, query)
    return {"route": decision.route, "papers_overview": papers, "user_question": query}


# ── Tool schemas ──────────────────────────────────────────────────────────────

class RetrieverInput(BaseModel):
    query: str = Field(description="Semantic query to search research paper chunks")
    k: int = Field(default=4, ge=1, le=10, description="Number of chunks to retrieve")


class WebSearchInput(BaseModel):
    optimized_query: str = Field(description="Query rewritten and optimized for web search")
    max_results: int = Field(default=3, ge=1, le=10, description="Number of web results to return")


# ── Tool helpers ──────────────────────────────────────────────────────────────

AGENT_PREVIEW_CHARS = 600  # how much of each new chunk the agent sees to judge coverage


def _doc_key(doc: Document) -> tuple[str, str]:
    source = doc.metadata.get("url") or doc.metadata.get("source") or doc.metadata.get("title") or ""
    return (str(source), doc.page_content.strip())


def _merge_unique(current: list | None, incoming: list[Document]) -> tuple[list[Document], list[Document]]:
    """Append only chunks not already collected. Returns (merged, newly_added)."""
    merged = list(current or [])
    seen = {_doc_key(d) for d in merged}
    added = []
    for doc in incoming:
        key = _doc_key(doc)
        if key not in seen:
            seen.add(key)
            merged.append(doc)
            added.append(doc)
    return merged, added


def _tool_report(source: str, found: list[Document], added: list[Document], merged: list[Document]) -> str:
    """What the agent sees after a tool call: the new chunks' text, so it can judge coverage."""
    if not added:
        return (
            f"Searched {source}: all {len(found)} result(s) were already collected — nothing new. "
            f"You have {len(merged)} chunk(s) in total. Do not repeat this query: either search for a "
            "missing aspect with a clearly different query, or stop if the context is sufficient."
        )
    lines = [
        f"Searched {source}: {len(added)} new chunk(s) added "
        f"({len(found) - len(added)} duplicate(s) skipped). Total collected: {len(merged)}.",
    ]
    for i, doc in enumerate(added, 1):
        title = doc.metadata.get("title") or doc.metadata.get("url") or "untitled"
        text = " ".join(doc.page_content.split())[:AGENT_PREVIEW_CHARS]
        lines.append(f"\n[{i}] ({title}) {text}")
    return "\n".join(lines)


# ── Tools ─────────────────────────────────────────────────────────────────────

@tool(args_schema=RetrieverInput)
def retrieve_from_vectorstore(
    query: str,
    k: int,
    session_id: Annotated[str, InjectedState("session_id")],
    current_docs: Annotated[list, InjectedState("retrieved_docs")],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> list:
    """Search the uploaded research paper vector store for relevant passages."""
    docs = vs_search(query=query, session_id=session_id, k=k)
    if not docs:
        return [ToolMessage(content="No relevant documents found in the vector store.", tool_call_id=tool_call_id)]
    merged, new_docs = _merge_unique(current_docs, docs)
    logger.info("TOOL      vector_search q=%r k=%d → %d new, %d duplicate, %d total",
                query, k, len(new_docs), len(docs) - len(new_docs), len(merged))
    return [
        ToolMessage(content=_tool_report("vector store", docs, new_docs, merged), tool_call_id=tool_call_id),
        Command(update={"retrieved_docs": merged}),
    ]


@tool(args_schema=WebSearchInput)
def web_search(
    optimized_query: str,
    max_results: int,
    current_docs: Annotated[list, InjectedState("retrieved_docs")],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> list:
    """Search the web for current or supplementary information using Tavily."""
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    results = client.search(optimized_query, max_results=max_results)
    if not results.get("results"):
        return [ToolMessage(content="No web results found.", tool_call_id=tool_call_id)]
    web_docs = [
        Document(
            page_content=r["content"],
            metadata={"url": r["url"], "title": r.get("title", "Web Result")},
        )
        for r in results["results"]
    ]
    merged, new_docs = _merge_unique(current_docs, web_docs)
    logger.info("TOOL      web_search q=%r → %d new, %d total  sources=%s",
                optimized_query, len(new_docs), len(merged), [d.metadata.get("url") for d in new_docs])
    return [
        ToolMessage(content=_tool_report(f"web search for '{optimized_query}'", web_docs, new_docs, merged),
                    tool_call_id=tool_call_id),
        Command(update={"retrieved_docs": merged}),
    ]


# ── Retrieval agent singletons ────────────────────────────────────────────────

RETRIEVAL_TOOLS = [retrieve_from_vectorstore, web_search]
retrieval_llm = with_tools("agent", RETRIEVAL_TOOLS)
base_tool_node = ToolNode(RETRIEVAL_TOOLS)

RETRIEVE_SYSTEM = (
    "You are a research assistant gathering context to answer a user's question about research papers.\n\n"
    "You have two tools available and full control over how you use them:\n\n"
    "1. retrieve_from_vectorstore — searches the uploaded paper collection.\n"
    "   You decide:\n"
    "   - query: the semantic search query (phrase it to best match relevant paper chunks)\n"
    "   - k: how many chunks to retrieve (1–10; use more for broad questions, fewer for specific ones)\n\n"
    "2. web_search — searches the live web via Tavily.\n"
    "   You decide:\n"
    "   - optimized_query: rewrite the user's question as a concise, keyword-rich web search query\n"
    "   - max_results: how many results to fetch (1–10)\n\n"
    "Choose the right source based on the question:\n"
    "- Questions about the uploaded papers → use retrieve_from_vectorstore\n"
    "- Questions about current events, recent developments, or supplementary information → use web_search\n"
    "- Call only one tool per turn.\n\n"
    "How much to gather (you can search at most twice):\n"
    "- Always make at least one tool call before stopping.\n"
    "- After the first result, stop if the chunks contain the facts the question asks for — "
    "they do not need to be complete or perfectly worded. Most questions need only one search.\n"
    "- Search a second time only if a specific part of the question is clearly missing, with a "
    "clearly different query that targets that part. Never repeat a query you already used.\n"
    "- To stop, reply with the single word DONE and no tool call.\n\n"
    "Do NOT produce a final answer. Only call tools to collect context, then reply DONE."
)


# ── Relevancy check ───────────────────────────────────────────────────────────

RELEVANCY_CHECK_SYSTEM = (
    "You decide whether retrieved document chunks contain the information needed to answer "
    "a user's question. Being on the same topic is NOT enough.\n\n"
    "Return is_relevant=true if the chunks state facts that answer the question, fully or in "
    "part (for a multi-part question, at least one part must be answered by the chunks).\n"
    "Return is_relevant=false if the chunks only discuss the same subject but do not contain "
    "what is asked — especially when the question asks for a specific fact (a number, score, "
    "date, name, price, count) that does not appear in the chunks.\n\n"
    "In `reason`, name the fact from the chunks that answers the question, or say what is missing."
)

# Every chunk the answer writer will see goes into the relevancy check, up to this length each.
RELEVANCY_CHUNK_CHARS = 1200

relevancy_llm = structured("relevancy", RelevancyDecision)
rewrite_llm = chat("rewrite")

QUERY_REWRITE_SYSTEM = (
    "You are a query rewriting assistant for a research paper retrieval system. "
    "The previous query failed to retrieve relevant document chunks. "
    "Rewrite the query using more specific or alternative terminology, "
    "domain-specific keywords, or a narrower sub-question.\n\n"
    "Return ONLY the rewritten query as plain text. No explanation, no preamble."
)


# ── Nodes ─────────────────────────────────────────────────────────────────────

def agent_node(state: RAGState) -> dict:
    current_attempts = state.get("retrieval_attempts", 0)
    # Once at the cap, stop without calling the LLM so the agent cannot emit more
    # tool calls. This prevents orphaned tool_call IDs from entering the persisted
    # message history. (Calling a tool-less LLM here is not reliable: some models,
    # e.g. gpt-oss on Groq, still try to call a tool and the provider rejects it.
    # generate_answer works from retrieved_docs, so this message is only a stop marker.)
    # retrieval llm --> tool call --> tool result
    if current_attempts >= MAX_RETRIEVAL_ATTEMPTS:
        logger.info("AGENT     retrieval cap (%d) reached → generate_answer", MAX_RETRIEVAL_ATTEMPTS)
        return {"messages": [AIMessage(content="Retrieval limit reached; answering from the context gathered so far.")]}
    system = RETRIEVE_SYSTEM + (
        "\n\nPapers uploaded in this session (title: opening excerpt):\n"
        f"{state.get('papers_overview') or '(unknown)'}\n"
        "Questions about these papers' subject belong to retrieve_from_vectorstore, not web_search."
    )
    messages = [{"role": "system", "content": system}] + state["messages"]
    response = retrieval_llm.invoke(messages)
    if not getattr(response, "tool_calls", None):
        logger.info("AGENT     stopped searching after %d call(s) (%d chunks collected)",
                    current_attempts, len(state.get("retrieved_docs") or []))
    updates: dict = {"messages": [response]}
    if getattr(response, "tool_calls", None):
        updates["retrieval_attempts"] = current_attempts + 1
    return updates


def _question(state: RAGState) -> str:
    """The user's own question. After a query rewrite, `query` holds the rewritten *search*
    query; reranking, the relevancy check and the answer must still target what was asked."""
    return state.get("user_question") or state["query"]


def select_context_node(state: RAGState) -> dict:
    """Keep only the chunks the answer writer needs.

    The agent may collect 10+ chunks over several searches; most are off-topic noise that
    lowers answer quality (padding, unsupported claims) and adds latency. Rerank everything
    collected against the question and keep the best CONTEXT_TOP_K.
    """
    docs = state.get("retrieved_docs") or []
    if len(docs) <= CONTEXT_TOP_K:
        return {}
    kept = (rerank(_question(state), docs, top_k=CONTEXT_TOP_K) if RERANKER_ENABLED
            else docs[:CONTEXT_TOP_K])
    logger.info("CONTEXT   kept %d of %d collected chunks for the answer", len(kept), len(docs))
    return {"retrieved_docs": kept}


def relevancy_check_node(state: RAGState) -> dict:
    query = _question(state)
    docs = state.get("retrieved_docs") or []
    doc_snippets = "\n\n---\n\n".join(doc.page_content[:RELEVANCY_CHUNK_CHARS] for doc in docs)
    if not doc_snippets:
        return {"is_relevant": False}
    prompt = (
        f"Question: {query}\n\nRetrieved chunks:\n{doc_snippets}\n\n"
        "Do these chunks contain the information needed to answer the question?"
    )
    decision: RelevancyDecision = relevancy_llm.invoke([
        {"role": "system", "content": RELEVANCY_CHECK_SYSTEM},
        {"role": "user", "content": prompt},
    ])
    logger.info("RELEVANCY is_relevant=%s  reason=%.150s", decision.is_relevant, decision.reason)
    return {"is_relevant": decision.is_relevant}


def query_rewrite_node(state: RAGState) -> dict:
    original_query = state["query"]
    rewrite_count = state.get("rewrite_count", 0)
    response = rewrite_llm.invoke([
        {"role": "system", "content": QUERY_REWRITE_SYSTEM},
        {"role": "user", "content": f"Original query: {original_query}\n\nWrite an improved search query."},
    ])
    rewritten = response.content.strip()
    logger.info("REWRITE   %r → %r", original_query, rewritten)
    return {
        "messages": [HumanMessage(content=rewritten, response_metadata={"kind": REWRITE_KIND})],
        "query": rewritten,
        "retrieved_docs": [],
        "retrieval_attempts": 0,
        "rewrite_count": rewrite_count + 1,
        "is_relevant": None,
    }


CLAIM_ANALYSIS_PROMPT = (
    "You are a research fact-checker. Given a claim from a research paper and "
    "a set of recent web and arXiv search results, determine:\n"
    "1. Has this claim been superseded, significantly challenged, or updated by more recent work?\n"
    "2. Identify up to 3 papers from the provided results that supersede or update the claim.\n\n"
    "Rules:\n"
    "- Use ONLY titles and URLs that appear verbatim in the provided search results.\n"
    "- Prefer arXiv paper links (arxiv.org) over general web links when available.\n"
    "- For each superseding paper, write one sentence explaining how it supersedes the claim.\n"
    "- If the claim still holds, set is_superseded=false and return an empty superseding_papers list.\n"
    "- verdict_summary should be 1-2 sentences suitable for display to the user."
)

verification_llm = structured("verifier", ClaimVerificationResult)


def verify_claim_node(state: RAGState) -> dict:
    claim = state["messages"][-1].content
    tavily_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])

    # General web search for recent work superseding the claim
    general_results = tavily_client.search(
        f"recent research superseding: {claim[:200]}",
        max_results=5,
    ).get("results", [])

    # arXiv-targeted search via web to get paper titles and links
    arxiv_results = tavily_client.search(
        f"site:arxiv.org {claim[:200]}",
        max_results=5,
    ).get("results", [])

    # Build context block
    lines = ["=== General Web Search Results ==="]
    for r in general_results:
        lines.append(
            f"Title: {r.get('title', '')}\n"
            f"URL: {r['url']}\n"
            f"Snippet: {r.get('content', '')[:300]}\n"
        )

    lines.append("=== arXiv Paper Search Results ===")
    for r in arxiv_results:
        lines.append(
            f"Title: {r.get('title', '')}\n"
            f"URL: {r['url']}\n"
            f"Snippet: {r.get('content', '')[:300]}\n"
        )

    context = "\n".join(lines)

    prompt = (
        f"{CLAIM_ANALYSIS_PROMPT}\n\n"
        f"Claim to verify:\n{claim}\n\n"
        f"Search Results:\n{context}"
    )
    result: ClaimVerificationResult = verification_llm.invoke([
        {"role": "user", "content": prompt}
    ])

    papers_dicts = [p.model_dump() for p in result.superseding_papers[:3]]
    return {
        "claim_verdict": result.verdict_summary,
        "claim_source": papers_dicts[0]["url"] if papers_dicts else None,
        "superseding_papers": papers_dicts,
    }


GROUNDED_ANSWER_PROMPT = """Answer the question using ONLY the numbered sources below.

Rules:
- Use only facts stated in the sources. Do not add background knowledge, examples, best practices or recommendations that the sources do not contain.
- If the sources do not contain the answer, say so plainly, e.g. "The uploaded document does not mention ...". Never guess or estimate a number, score, date, name or price.
- If the sources answer only part of the question, answer that part and say which part is not covered.
- Be concise: start with the direct answer. Use 2-6 sentences or a short bullet list; write more only when the question asks for detail, a comparison or a list of many items. Avoid tables unless asked for one.
- After each fact, cite the number of its source in square brackets, e.g. [1] or [2][4]. Use only this format.

Sources:
{context}

Question: {question}"""


def _source_label(doc: Document, i: int) -> str:
    """Citation label for a chunk: page number for documents, URL for web results."""
    if doc.metadata.get("url"):
        return f"[{i}] {doc.metadata.get('title') or 'Web result'} — {doc.metadata['url']}"
    title = doc.metadata.get("title") or "document"
    page = doc.metadata.get("page")
    return f"[{i}] {title}, p. {page + 1}" if isinstance(page, int) else f"[{i}] {title}"


def _format_context(docs: list[Document]) -> str:
    return "\n\n".join(f"{_source_label(d, i)}\n{d.page_content}" for i, d in enumerate(docs, 1))


# Message markers (in response_metadata["kind"]) so the UI can rebuild a clean chat history.
ANSWER_KIND = "answer"          # final reply shown to the user
REWRITE_KIND = "query_rewrite"  # internal rewritten search query (hidden in the UI)


_NATIVE_CITATION = re.compile(r"【(\d+)(?:†[^】]*)?】")


def _normalize_citations(answer: str) -> str:
    """gpt-oss tends to cite in its own training format, 【1†L1-L3】, even when told to use [1].
    Convert to [1] so the citations match the numbered sources shown in the UI."""
    return _NATIVE_CITATION.sub(r"[\1]", answer)


def _cited_sources(answer: str, docs: list[Document]) -> list[dict]:
    """Numbered sources for the UI: the ones the answer cites, or all of them if it cites none."""
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    out = []
    for i, d in enumerate(docs, 1):
        if cited and i not in cited:
            continue
        page = d.metadata.get("page")
        out.append({
            "n": i,
            "title": d.metadata.get("title") or "Web result",
            "page": page + 1 if isinstance(page, int) else None,
            "url": d.metadata.get("url"),
            "excerpt": " ".join(d.page_content.split())[:300],
        })
    return out


def _generate(prompt: str) -> str:
    msg = generator_llm.invoke([{"role": "user", "content": prompt}])
    return msg.content + (TRUNCATION_NOTE if was_truncated(msg) else "")


def generate_answer_node(state: RAGState) -> dict:
    route = state.get("route")
    query = _question(state)
    sources: list[dict] = []

    if route == "retrieve":
        if state.get("is_relevant") is False and state.get("rewrite_count", 0) >= 1:
            answer = (
                f"I couldn't find the answer to \"{query}\" in the uploaded papers, even after "
                "searching again with a reworded query, so I won't guess. The papers may not cover "
                "this. Try rephrasing the question, or upload a paper that covers it."
            )
        else:
            docs = state.get("retrieved_docs") or []
            if not docs:
                answer = "I don't know the answer."
            else:
                prompt = GROUNDED_ANSWER_PROMPT.format(context=_format_context(docs), question=query)
                answer = _normalize_citations(_generate(prompt))
                sources = _cited_sources(answer, docs)

    elif route == "verify_claim":
        verdict = state.get("claim_verdict", "")
        papers = state.get("superseding_papers") or []
        claim_text = state["query"]
        if papers:
            papers_block = "\n\n".join(
                f"{i + 1}. **{p['title']}**\n   {p['summary']}\n   Link: {p['url']}"
                for i, p in enumerate(papers)
            )
            answer = (
                f"**Claim Verification Result**\n\n"
                f"> {claim_text}\n\n"
                f"**Verdict:** {verdict}\n\n"
                f"**Superseding Papers:**\n\n{papers_block}\n\n"
                f"---\n"
                f"*You can load any of these papers into your knowledge base "
                f"to continue your research with the latest findings.*"
            )
        else:
            answer = (
                f"**Claim Verification Result**\n\n"
                f"> {claim_text}\n\n"
                f"**Verdict:** {verdict}\n\n"
                f"*No papers directly superseding this claim were found in recent literature.*"
            )

    else:  # direct_answer
        prompt = f"Answer from your knowledge.\n\nQuestion: {query}"
        answer = _generate(prompt)

    logger.info("ANSWER    route=%s  docs=%d  %d chars", route, len(state.get("retrieved_docs") or []), len(answer))
    # Mark the user-facing reply in the message history (the agent's tool-call and "DONE"
    # messages are AIMessages too) and keep its sources for the UI. response_metadata is
    # stored by the checkpointer but never sent to the model provider (`name` would be).
    message = AIMessage(content=answer, response_metadata={"kind": ANSWER_KIND, "sources": sources})
    return {"answer": answer, "sources": sources, "messages": [message]}


# ── Graph ─────────────────────────────────────────────────────────────────────

MAX_RETRIEVAL_ATTEMPTS = 2  # 13/25 eval questions used all 3 searches; a third rarely added anything
CONTEXT_TOP_K = int(os.getenv("CONTEXT_TOP_K", "6"))  # chunks passed to the answer writer


def route_query(state: RAGState) -> str:
    return state["route"]


def agent_routing(state: RAGState) -> str:
    # Always execute pending tool calls first — shortcutting here would leave
    # an AIMessage with tool_calls unmatched by ToolMessages in the checkpointer,
    # corrupting history for all future turns in the same session.
    # Whether the agent stopped by itself or hit the search limit, the context is always
    # trimmed and checked before answering. (Skipping the check at the limit let the
    # answer writer invent facts when the papers did not contain the answer.)
    if tools_condition(state) == "tools":
        return "retrieval"
    return "select_context"


def after_relevancy_routing(state: RAGState) -> str:
    if state.get("is_relevant", False):
        return "generate_answer"
    if state.get("rewrite_count", 0) < 1:
        return "query_rewrite"
    return "generate_answer"


def build_graph(db_path: str = "checkpoints.db"):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn)

    graph = StateGraph(RAGState)
    graph.add_node("router", router_node)
    graph.add_node("agent_node", agent_node)
    graph.add_node("retrieval", base_tool_node)
    graph.add_node("select_context", select_context_node)
    graph.add_node("relevancy_check", relevancy_check_node)
    graph.add_node("query_rewrite", query_rewrite_node)
    graph.add_node("verify_claim", verify_claim_node)
    graph.add_node("generate_answer", generate_answer_node)

    graph.set_entry_point("router")

    graph.add_conditional_edges(
        "router",
        route_query,
        {
            "retrieve": "agent_node",
            "verify_claim": "verify_claim",
            "direct_answer": "generate_answer",
        },
    )

    graph.add_conditional_edges(
        "agent_node",
        agent_routing,
        {
            "retrieval": "retrieval",
            "select_context": "select_context",
        },
    )
    graph.add_edge("retrieval", "agent_node")
    graph.add_edge("select_context", "relevancy_check")

    graph.add_conditional_edges(
        "relevancy_check",
        after_relevancy_routing,
        {"query_rewrite": "query_rewrite", "generate_answer": "generate_answer"},
    )
    graph.add_edge("query_rewrite", "agent_node")

    graph.add_edge("verify_claim", "generate_answer")
    graph.add_edge("generate_answer", END)

    return graph.compile(checkpointer=checkpointer)

