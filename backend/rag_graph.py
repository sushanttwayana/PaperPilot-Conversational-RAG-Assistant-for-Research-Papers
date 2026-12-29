import logging
import os
import re
from collections import Counter
import sqlite3
import uuid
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
    question_scope: str | None  # "specific" (one fact) or "broad" (several points); see question_scope()
    raw_question: str | None  # what the user typed, when it was rewritten into a standalone question
    rejected_docs: list[Document]  # chunks of the search the relevancy check rejected (before the rewrite)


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
        # Before phase 5 (r17 "Is it still true that BERT is SOTA on GLUE?" went to retrieve,
        # read as a "changes over time" question under (b)):
        # "  verify_claim — The user wants to check whether a specific claim or finding "
        # "from a paper is still accurate or has been superseded.\n"
        "  verify_claim — The user asks whether a claim, finding or result still holds: "
        "whether it is still true, still accurate, still the best or state of the art, or has "
        "been superseded, beaten or overturned by newer work. This applies whether the claim "
        "comes from an uploaded paper or is stated by the user "
        "(e.g. 'Does the finding that X improves Y still hold?', "
        "'Is model Z still the best on that dataset?', "
        "'Has the result that W needs N parameters been overturned since?'). "
        "A question about whether a stated claim still holds is verify_claim, not retrieve, "
        "even though the answer may have changed over time.\n"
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


# ── Question scope ────────────────────────────────────────────────────────────
# One cheap, deterministic decision (no LLM call) that sizes both the context and the
# answer. "specific" questions ask for one fact (a number, name, date, yes/no) and get a
# few chunks and a 1-3 sentence answer. "broad" questions (compare / list / explain how /
# factors / steps / feedback / summarize, or two questions in one) get more chunks and an
# answer that covers every point the sources give. The 5 Dec evaluation showed why: one
# fixed size (6 chunks, 2-6 sentences) made broad answers correct but incomplete.
# When unsure, long questions count as broad: a slightly longer answer costs less than a
# missing fact.
_BROAD_KW = re.compile(
    r"\b(compar\w*|contrast\w*|differ\w*|versus|vs\.?|list\w*|enumerat\w*|summar\w*|overview|"
    r"explain\w*|describ\w*|why|factors?|reasons?|steps?|recommend\w*|advantages?|disadvantages?|"
    r"pros|cons|benefits?|risks?|challenges?|limitations?|weaknes\w*|strengths?|feedback|"
    r"critici\w*|concerns?|implications?|impacts?|relat\w*|role|approach\w*|architecture|"
    r"workflows?|process\w*|features?|capabilit\w*|vulnerabilit\w*|lessons?|metrics|"
    r"contributions?|findings?|main|key|happen\w*)\b", re.I)
_HOW = re.compile(r"\bhow (?:does|do|did|can|could|would|should|is|are|was|were)\b", re.I)
_SPECIFIC_CUE = re.compile(
    r"\b(how (?:many|much|long|old)|when|who|where|which|score[ds]?|number|count|percentage|"
    r"price|cost|date|year|version|name)\b", re.I)

# "X ..., and which/what/how Y?" asks two things at once.
_MULTI_PART = re.compile(r"\b(?:and|also|as well as)\s+(?:what|which|how|why|who|when|where)\b", re.I)


def question_scope(q: str) -> str:
    if _BROAD_KW.search(q) or _MULTI_PART.search(q):
        return "broad"
    if _HOW.search(q) and not _SPECIFIC_CUE.search(q):
        return "broad"
    if _SPECIFIC_CUE.search(q) or len(q.split()) <= 12:
        return "specific"
    return "broad"


# ── Follow-up questions ───────────────────────────────────────────────────────
# A follow-up like "How much does that option cost?" only makes sense with the earlier
# turn. The retrieval agent sees the chat history, but the router, reranker, relevancy
# check and answer writer only see the question itself — so a follow-up is first
# rewritten into a standalone question ("How much does a Raspberry Pi deployment of
# Moltbot cost?") that every step then uses. The rewrite costs one call on the fast
# tier (local Ollama), and only runs when the question looks like it depends on context.

_FOLLOW_UP = re.compile(
    r"\b(it|its|it's|they|them|their|theirs|this|that|these|those|he|him|his|she|her|"
    r"above|previous|earlier|former|latter|same|such|there|then)\b", re.I)

CONTEXTUALIZE_SYSTEM = (
    "You rewrite the user's latest question so it can be understood without the "
    "conversation. Replace pronouns and references (it, that, this option, they, the "
    "same, there...) with what they refer to in the earlier turn. Keep everything else "
    "as the user wrote it: same intent, same scope, no added details or assumptions. "
    "Do not answer the question. If it already makes sense on its own, return it unchanged.\n\n"
    "Return ONLY the rewritten question, as plain text."
)


def _previous_turn(messages: list) -> tuple[str, str] | None:
    """(previous user question, previous answer) before the latest message, if any."""
    question = answer = None
    for msg in reversed(messages[:-1]):
        if isinstance(msg, AIMessage) and answer is None and msg.response_metadata.get("kind") == ANSWER_KIND:
            answer = msg.content
        elif (isinstance(msg, HumanMessage)
              and msg.response_metadata.get("kind") != REWRITE_KIND):
            question = msg.content
            break
    return (question, answer or "") if question else None


def _standalone_question(messages: list) -> str:
    """The latest question, rewritten to stand alone if it refers back to the previous turn."""
    question = messages[-1].content
    previous = _previous_turn(messages)
    if not previous or not (_FOLLOW_UP.search(question) or len(question.split()) <= 5):
        return question
    prev_q, prev_a = previous
    try:
        response = rewrite_llm.invoke([
            {"role": "system", "content": CONTEXTUALIZE_SYSTEM},
            {"role": "user", "content": (
                f"Earlier question: {prev_q}\n"
                f"Earlier answer (excerpt): {prev_a[:600]}\n\n"
                f"Latest question: {question}\n\nRewritten latest question:")},
        ])
        rewritten = response.content.strip().strip('"').strip()
    except Exception as exc:  # never fail a turn because the rewrite failed
        logger.warning("FOLLOW-UP rewrite failed (%s) — using the question as typed", exc)
        return question
    if not rewritten or len(rewritten) > 4 * len(question) + 200:
        return question  # empty or an answer instead of a question
    if rewritten != question:
        logger.info("FOLLOW-UP %r → %r", question, rewritten)
    return rewritten


def router_node(state: RAGState) -> dict:
    typed = state["messages"][-1].content
    query = _standalone_question(state["messages"])
    papers = _papers_block(state.get("session_id"))  # fetched once per question, reused by the agent
    decision: RouterDecision = router_chain.invoke({"query": query, "papers": papers})
    scope = question_scope(query)
    logger.info("ROUTER    route=%s  scope=%s  query=%.120s", decision.route, scope, query)
    return {"route": decision.route, "papers_overview": papers, "user_question": query,
            "query": query, "question_scope": scope,
            "raw_question": typed if query != typed else None,
            "rejected_docs": []}  # reset every turn: the checkpointer keeps state between turns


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


# A question about what an uploaded document says ("does the Transformer paper report…",
# "according to the report…") can only be answered from that document. In the 12 Dec
# evaluation (m05) the paper had no star count, the query rewrite turned "does the paper
# report" into "how many stars does the repository have", the agent searched the web and
# answered "7 stars" from an unrelated GitHub copy. So web search is refused for such
# questions, unless they ask about something current ("latest", "still", "today"...),
# which is what web search is for.
_DOC_SCOPED = re.compile(
    r"\b(?:according to|in|from|does|do|did|is|are|was|were)\s+(?:the|this|that|these|those|my|our|"
    r"uploaded)\s+(?:[\w-]+\s+){0,3}?(?:papers?|reports?|documents?|articles?|stud(?:y|ies)|pdfs?)\b",
    re.I)
_TIME_SENSITIVE = re.compile(
    r"\b(?:latest|today|now|currently|current|recent(?:ly)?|still|superseded|since|newer|"
    r"this (?:year|month|week)|20\d\d)\b", re.I)


def is_document_scoped(question: str) -> bool:
    return bool(_DOC_SCOPED.search(question)) and not _TIME_SENSITIVE.search(question)


@tool(args_schema=WebSearchInput)
def web_search(
    optimized_query: str,
    max_results: int,
    current_docs: Annotated[list, InjectedState("retrieved_docs")],
    user_question: Annotated[str | None, InjectedState("user_question")],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> list:
    """Search the web for current or supplementary information using Tavily."""
    if user_question and is_document_scoped(user_question):
        logger.info("TOOL      web_search refused: the question asks what an uploaded document says")
        return [ToolMessage(
            content=("Not searched: the question asks what the uploaded document says, and web pages "
                     "cannot answer that. Use retrieve_from_vectorstore; if the document does not "
                     "contain the answer, reply DONE."),
            tool_call_id=tool_call_id)]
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

# The relevancy check reads the best chunks (reranked order), up to this length each.
# It only has to find one part of the answer, so 6 chunks are enough even when a broad
# question passes 10 to the answer writer, and the prompt stays within the local
# qwen3:8b context window (6 x 1,200 chars ≈ 1,800 tokens).
RELEVANCY_CHUNK_CHARS = 1200
RELEVANCY_MAX_CHUNKS = 6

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
        + _SEARCH_SIZE_HINT[_scope(state)]
        + (f"\n\nThe latest message is a follow-up. As a standalone question it reads: "
           f"\"{state['user_question']}\"" if state.get("raw_question") else "")
    )
    messages = [{"role": "system", "content": system}] + state["messages"]
    response = retrieval_llm.invoke(messages)
    if (not getattr(response, "tool_calls", None) and current_attempts == 0
            and not state.get("retrieved_docs")):
        # The prompt says "always search at least once", but a follow-up whose topic was
        # already answered in the chat history can make the model reply DONE without
        # searching (seen in the 12 Dec evaluation, f01/f03: 0 searches → 0 chunks → "I
        # couldn't find it"). Don't rely on the model: run the search ourselves with the
        # standalone question, in the same shape as a model-issued tool call.
        query = _question(state)
        k = min(_context_top_k(state), 10)  # RetrieverInput allows at most 10
        logger.warning("AGENT     made no search on the first attempt → searching the vector store "
                       "for %r (k=%d)", query, k)
        response = AIMessage(content="", tool_calls=[{
            "name": "retrieve_from_vectorstore", "args": {"query": query, "k": k},
            "id": f"forced_{uuid.uuid4().hex[:12]}", "type": "tool_call"}])
    if not getattr(response, "tool_calls", None):
        logger.info("AGENT     stopped searching after %d call(s) (%d chunks collected)",
                    current_attempts, len(state.get("retrieved_docs") or []))
    updates: dict = {"messages": [response]}
    if getattr(response, "tool_calls", None):
        updates["retrieval_attempts"] = current_attempts + 1
    return updates


def _scope(state: RAGState) -> str:
    return state.get("question_scope") or "broad"


def _context_top_k(state: RAGState) -> int:
    return CONTEXT_TOP_K_BROAD if _scope(state) == "broad" else CONTEXT_TOP_K


_SEARCH_SIZE_HINT = {
    "specific": "\n\nThis question asks for a specific fact: use k=4-6.",
    "broad": "\n\nThis question asks for several points (a comparison, list, explanation or "
             "summary): use k=8-10 so the search covers every relevant section.",
}


def _question(state: RAGState) -> str:
    """The user's own question. After a query rewrite, `query` holds the rewritten *search*
    query; reranking, the relevancy check and the answer must still target what was asked."""
    return state.get("user_question") or state["query"]


def select_context_node(state: RAGState) -> dict:
    """Keep only the chunks the answer writer needs.

    The agent may collect 10+ chunks over several searches; most are off-topic noise that
    lowers answer quality (padding, unsupported claims) and adds latency. Rerank everything
    collected against the question and keep the best CONTEXT_TOP_K (specific questions) or
    CONTEXT_TOP_K_BROAD (broad ones, whose facts are spread over more sections).
    """
    docs = state.get("retrieved_docs") or []
    top_k = _context_top_k(state)
    if len(docs) <= top_k:
        return {}
    kept = (rerank(_question(state), docs, top_k=top_k) if RERANKER_ENABLED
            else docs[:top_k])
    logger.info("CONTEXT   kept %d of %d collected chunks for the answer (scope=%s)",
                len(kept), len(docs), _scope(state))
    return {"retrieved_docs": kept}


def relevancy_check_node(state: RAGState) -> dict:
    query = _question(state)
    docs = state.get("retrieved_docs") or []
    doc_snippets = "\n\n---\n\n".join(
        doc.page_content[:RELEVANCY_CHUNK_CHARS] for doc in docs[:RELEVANCY_MAX_CHUNKS])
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
        # Keep the rejected chunks: if the second search finds nothing better, the refusal
        # still says what the document does contain about the topic (m05 lost its only
        # related chunk here, when the second attempt tried the web and was refused).
        "rejected_docs": state.get("retrieved_docs") or [],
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
- {length_rule}
- Do not repeat a point, and do not pad: no introductions, background or closing summaries. Avoid tables unless asked for one.
- After each fact, cite the number of its source in square brackets, e.g. [1] or [2][4]. Use only this format.

Sources:
{context}

Question: {question}"""


# Phase 5, step 2. When the document does not answer the question, the single-judge
# (Kimi K2.5) grades of phase 4 passed the refusal itself but marked u03, u06, u08 and m05
# down (0.6-0.7) because it "fails to mention what the report actually does say": e.g. the
# "tens of thousands of active deployments" estimate when asked for daily active users.
RELATED_FACTS_PROMPT = """A user asked: {question}

The sources below do not contain that exact answer (this has already been checked and told to the user). Your job: give the user the nearest information the sources DO contain about the same aspect of the subject (for example its money and pricing, its users and adoption, its hardware and setup, its organisation and people, its test results, its code and licence). Examples (topics unlike the sources, to show the pattern):
- Asked how many employees a company has; the sources only say it was "started by three founders" -> give that.
- Asked for a model's accuracy on dataset X; the sources report its accuracy on dataset Y -> give the result on Y, naming Y.
- Asked for the price of a tool; the sources say it is free to download -> say it is free.
- Asked for a company's office address; the sources say it is run by volunteers online -> give that.

Pick the fact closest to what was asked, on the same aspect, not merely about the same product: a general rating, a popularity figure or praise does not answer a question about a benchmark score, a requirement or a business figure.

Write one or two sentences, using only facts stated in the sources and keeping close to their wording, each followed by its source number in square brackets. Do not interpret the facts or draw conclusions from them, do not say that the answer is missing, and do not guess.
Almost always some source touches that aspect: give it. Reply with exactly NONE only if the sources are about a completely different subject.

Sources:
{context}"""


# Phase 5, step 5 (run 1, 29 Dec): the related fact now caused most Abstention failures. It
# was on another aspect than the question (interface *languages* answered with messaging
# platforms; a *benchmark* score with an overall rating) or added an interpretation ("not a
# company with a headquarters"). One prompt cannot be both eager (m05 needs its URL) and
# strict, so a second call checks the candidate and drops it if it is off-aspect. A bare
# refusal scores better than one with an off-aspect fact.
RELATED_FACT_CHECK_PROMPT = """A user asked a question that the document cannot answer. Before telling them so, we want to add one related fact from the document. Check the candidate.

Question: {question}

Candidate related fact: {fact}

Sources (the fact cites them by number):
{context}

Answer YES only if all hold:
1. It is about the document, paper or product the question names, not another one.
2. It is on the same aspect as the question, so a reader would find it a useful substitute. A close neighbour is fine. Examples of YES: asked for the number of customers, given an estimate of installations; asked for annual profit, given the product's price; asked for a score on one test, given the score on another test. Examples of NO: asked for a test score, given a general user rating; asked for the list of supported currencies, given a list of payment features; asked for a founding date, given a popularity figure.
3. The sources state it: it adds no interpretation, conclusion or comparison of its own.

Reply with exactly YES or NO."""

# Length rule per question scope (see question_scope). The 5 Dec evaluation: a single
# "2-6 sentences" rule fixed padding but made broad answers drop facts (Correctness
# 0.89 → 0.72, judge: "correct but omits key facts"). Broad answers must be complete —
# complete means every point *the sources* give, never outside knowledge.
# 23 Dec 2026, from the single-judge (Kimi K2.5) re-grade of phase 3: broad answers were
# already LONGER than the expected answers yet missed their central points, because
# they gave bullets to loosely related facts from 8-10 chunks (g25, g03, g01); specific
# answers (77-170 chars) dropped the qualifiers that make a fact complete: which model
# variant, date, baseline, conditions (m01, m03, g04). Previous rules, kept for reference:
#   "specific": "Answer in 1-3 sentences: the direct answer first, then only the detail that supports it.",
#   "broad": ("This question asks for several points. Start with a one-sentence direct answer, then a "
#             "bulleted list that covers every distinct point in the sources that answers the question "
#             "(usually 4-10 bullets), one fact per bullet, each bullet one or two sentences with its "
#             "citation. Include supporting specifics the sources give (names, numbers, short quotes)."),
ANSWER_LENGTH_RULE = {
    "specific": (
        "Answer in 2-4 sentences: the direct answer first, then the qualifiers the sources give "
        "that make it complete and precise — which version, model or variant it applies to, the "
        "date, the units, the conditions, and what it is compared with (e.g. a previous record)."
    ),
    "broad": (
        "This question asks for several points. Start with a one-sentence direct answer that names "
        "the central point. Then give a bulleted list of the distinct points in the sources that "
        "answer THIS question (usually 3-8 bullets), most important first, one fact per bullet, "
        "each bullet one or two sentences with its citation and the specifics the sources give "
        "(names, numbers, dates, short quotes). Leave out facts from the sources that are only "
        "loosely related to the question, even if they are interesting."
    ),
}


# Phase 5, step 4a: broad answers in two passes. Phase 4 answers left out facts that were in
# their chunks (Contextual Recall 1.00 on 10 of the 14 questions below 0.85 Correctness, e.g.
# g22's "no code review or security audit", g19's "any machine that can run a modern browser").
# A single "cover every point" rule hardly changed that; first listing every relevant fact,
# then writing the answer from that list, did. On the phase 4 chunks (same retrieval, only the
# prompt changed): broad Correctness 0.71 -> 0.80, Faithfulness 0.92 -> 0.95, median ~1,080
# chars (was ~810). Specific questions keep the single pass with ANSWER_LENGTH_RULE["specific"];
# ANSWER_LENGTH_RULE["broad"] is still used if the fact list comes back empty.
# "Exactly as the sources write them": with paraphrased facts, m04 and g03 said "Clawdbot" was
# too similar to "Claude" where the source says "Clawd" (judged a factual error).
# Capped at 12: uncapped, g01 (a "compare X with Y" question) listed 40 facts and became a
# 3,113-character answer that took 124 s; g15 grew to 2,245 characters and lost Correctness.
RELEVANT_FACTS_PROMPT = """List the facts in the numbered sources below that help answer the question, including the report's own explanation of why it matters or what it shows, if given. At most 12 facts, most important first; merge facts that say the same thing. One fact per line, each with its source number, e.g. "- ... [2]". Use only what the sources state, keep their qualifiers, keep names, titles and quoted terms exactly as the sources write them, and leave out facts about other topics.

Sources:
{context}

Question: {question}"""

BROAD_FROM_FACTS_RULE = (
    "This question asks for several points. Start with a direct answer of one or two sentences that "
    "names the main points. Then a bulleted list, most important first, grouping closely related facts "
    "into one bullet; each bullet one or two sentences with its citation and the specifics the sources "
    "give. The list of relevant facts below was taken from the sources for this question: cover every "
    "one of them.\n\nRelevant facts:\n{facts}"
)


def _length_rule(scope: str, context: str, question: str) -> str:
    if scope != "broad":
        return ANSWER_LENGTH_RULE[scope]
    facts = _normalize_citations(_generate(RELEVANT_FACTS_PROMPT.format(context=context, question=question))).strip()
    logger.info("FACTS     %d relevant facts listed for the broad answer", facts.count("\n- ") + facts.startswith("-"))
    return BROAD_FROM_FACTS_RULE.format(facts=facts) if facts else ANSWER_LENGTH_RULE["broad"]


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


def _related_fact(query: str, docs: list[Document]) -> tuple[str, list[Document]]:
    """One cited fact on the same aspect as the question, or "", and the chunks its citation
    numbers refer to (see RELATED_FACT_CHECK_PROMPT).

    Two tries: m05 got no cited fact in 1 of 6 runs from the same chunks (run-to-run
    variation), so an empty or rejected first reply is asked once more.
    """
    titles = {d.metadata.get("title") for d in docs}
    if len(titles) > 1 and RERANKER_ENABLED:
        # Several documents (multi-doc session): take facts only from the document most of
        # the retrieved chunks come from (the searches targeted it; ties go to the reranker's
        # first). With m05 ("…the Transformer paper…"), a Moltbot chunk with "103,000 GitHub
        # stars" next to the paper's repository URL made the model answer NONE or quote the
        # wrong document's stars, and the reranker alone put that Moltbot chunk first.
        ranked = rerank(query, docs, top_k=len(docs))
        counts = Counter(d.metadata.get("title") for d in ranked)
        top = max(counts, key=lambda t: (counts[t], -next(i for i, d in enumerate(ranked)
                                                          if d.metadata.get("title") == t)))
        docs = [d for d in ranked if d.metadata.get("title") == top]
    context = _format_context(docs)
    for attempt in (1, 2):
        fact = _normalize_citations(_generate(RELATED_FACTS_PROMPT.format(
            question=query, context=context))).strip()
        if not fact or fact.strip(" .").upper() == "NONE" or "[" not in fact:
            logger.info("RELATED   try %d: no cited fact (%r)", attempt, fact[:80])
            continue
        verdict = _generate(RELATED_FACT_CHECK_PROMPT.format(
            question=query, fact=fact, context=context)).strip().upper()
        if verdict.startswith("YES"):
            logger.info("RELATED   try %d: kept %r", attempt, fact[:120])
            return fact, docs
        logger.info("RELATED   try %d: dropped (off-aspect or interpreted) %r", attempt, fact[:120])
    return "", docs


def generate_answer_node(state: RAGState) -> dict:
    route = state.get("route")
    query = _question(state)
    sources: list[dict] = []
    used_docs: list[Document] | None = None  # set when the answer used chunks other than retrieved_docs

    if route == "retrieve":
        if state.get("is_relevant") is False and state.get("rewrite_count", 0) >= 1:
            # Say plainly that the documents don't contain it: two searches and two relevancy
            # checks found nothing. The single-judge re-grade of phase 3 (Kimi K2.5) scored the
            # old hedged wording ("I couldn't find… the papers may not cover this") 0.6-0.7 on
            # Abstention, and "The uploaded document does not mention…" 0.8.
            # answer = (
            #     f"I couldn't find the answer to \"{query}\" in the uploaded papers, even after "
            #     "searching again with a reworded query, so I won't guess. The papers may not cover "
            #     "this. Try rephrasing the question, or upload a paper that covers it."
            # )
            # Phase 4 wording, kept for reference. The phase 5 grades marked down its search
            # narration ("searched it twice… reworded query") and the upload hint as
            # extraneous on u01, u04, u05, u07 and u09:
            # answer = (
            #     f"The uploaded document does not contain this information: I searched it twice "
            #     f"(the second time with a reworded query) for \"{query}\" and found nothing that "
            #     "answers it, so I won't guess or estimate. If you have a document that covers "
            #     "this, upload it and ask again."
            # )
            answer = "The uploaded document does not contain this information, so I won't guess or estimate it."
            # What the document does say about the topic, from the chunks of both searches.
            seen, docs = set(), []
            for d in (state.get("retrieved_docs") or []) + (state.get("rejected_docs") or []):
                if d.page_content not in seen:
                    seen.add(d.page_content)
                    docs.append(d)
            docs = docs[:CONTEXT_TOP_K]
            # Before step 5 (one call, no check):
            # related = ""
            # if docs:
            #     related = _normalize_citations(_generate(RELATED_FACTS_PROMPT.format(
            #         question=query, context=_format_context(docs)))).strip()
            related, docs = _related_fact(query, docs) if docs else ("", docs)
            if related:
                answer += f" What it does say on this topic: {related}"
                sources = _cited_sources(related, docs)
                used_docs = docs
        else:
            docs = state.get("retrieved_docs") or []
            if not docs:
                answer = "I don't know the answer."
            else:
                context = _format_context(docs)
                # Before step 4a: length_rule=ANSWER_LENGTH_RULE[_scope(state)]
                prompt = GROUNDED_ANSWER_PROMPT.format(
                    context=context, question=query,
                    length_rule=_length_rule(_scope(state), context, query))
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
    out = {"answer": answer, "sources": sources, "messages": [message]}
    if used_docs is not None:  # so the chunks behind the answer are what the caller (and eval) sees
        out["retrieved_docs"] = used_docs
    return out


# ── Graph ─────────────────────────────────────────────────────────────────────

MAX_RETRIEVAL_ATTEMPTS = 2  # 13/25 eval questions used all 3 searches; a third rarely added anything
CONTEXT_TOP_K = int(os.getenv("CONTEXT_TOP_K", "6"))  # chunks passed to the answer writer (specific questions)
CONTEXT_TOP_K_BROAD = int(os.getenv("CONTEXT_TOP_K_BROAD", "10"))  # ... for broad questions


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

