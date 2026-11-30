import logging
import os
from datetime import date
from typing import Generator

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from tavily import TavilyClient

from backend.llm_config import stream_text, structured
from backend.models import BtwRouteDecision

load_dotenv()
logger = logging.getLogger(__name__)

decision_llm = structured("utility", BtwRouteDecision)  # needs web search?


def handle_btw(query: str) -> Generator[str | object, None, None]:
    """Off-topic side channel — never touches the vector store or checkpointer."""
    # The model must know today's date, otherwise it cannot tell that e.g. "2026"
    # or "current prime minister" is beyond its training data.
    route_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "Today's date is {today}. Your training data is older than today, so you do not know "
         "what has happened recently.\n\n"
         "Decide whether answering the question needs a real-time web search.\n\n"
         "needs_web_search = true when the answer can change over time or may have changed since "
         "your training data: who currently holds a role or office (president, prime minister, CEO, "
         "champion), recent or upcoming events, news, prices, scores, weather, releases, latest "
         "versions, statistics, or anything that mentions 'current', 'latest', 'now', 'today', "
         "'this year', 'recent', or a year close to today's date.\n"
         "needs_web_search = false only for stable knowledge that does not change: definitions, "
         "concepts, science, math, history long settled, how-to explanations.\n\n"
         "If you are unsure, choose true."),
        ("human", "{query}"),
    ])
    decision = (route_prompt | decision_llm).invoke({"query": query, "today": date.today().isoformat()})
    logger.info("BTW       needs_web_search=%s  query=%.120s", decision.needs_web_search, query)

    if decision.needs_web_search:
        client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
        results = client.search(query, max_results=3)
        logger.info("BTW       web results: %s", [r["url"] for r in results["results"]])
        context = "\n\n".join(r["content"] for r in results["results"])
        sources = "\n".join(f"- {r['url']}" for r in results["results"])

        answer_prompt = ChatPromptTemplate.from_messages([
            ("system",
             "Answer the question using the web search results below. Be concise.\n\n"
             f"Results:\n{context}\n\nSources:\n{sources}"),
            ("human", "{query}"),
        ])
    else:
        answer_prompt = ChatPromptTemplate.from_messages([
            ("system", "Answer the question concisely from your general knowledge."),
            ("human", "{query}"),
        ])

    # Text chunks, plus STREAM_RESTART if a model failed mid-answer (app.py clears the text).
    yield from stream_text("generator", answer_prompt.invoke({"query": query}))
