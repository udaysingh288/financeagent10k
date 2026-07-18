"""
Conversation Agent — first node in the graph.
Decides: which ticker(s) are relevant, whether retrieval is needed,
and sets the route for the conditional edge.
"""
import os
import json
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from langsmith import traceable
from .state import GraphState
from .evaluators import eval_conversation_agent

_llm = None

def _get_llm():
    global _llm
    if _llm is None:
        _llm = ChatAnthropic(
            model="claude-haiku-4-5-20251001",
            temperature=0,
            api_key=os.getenv("ANTHROPIC_API_KEY")
        )
    return _llm

_SYSTEM = """You are a routing assistant for a financial document chatbot.
Given the user question and recent conversation history, output JSON only:

{
  "ticker_filter": ["KO" | "AMZN" | both | []],
  "needs_retrieval": true | false,
  "route": "retrieve" | "answer_from_memory" | "clarify",
  "reason": "<one sentence>"
}

Rules:
- ticker_filter: list of tickers mentioned or implied. [] means both / general.
- needs_retrieval=false only if the question was fully answered in the last 1-2 turns.
- route="retrieve" when document lookup is needed.
- route="answer_from_memory" when the answer exists in conversation history.
- route="clarify" when the question is too vague to answer.

Available tickers: KO (Coca-Cola), AMZN (Amazon).
"""


@traceable(name="conversation_agent", tags=["router"])
def conversation_agent(state: GraphState) -> dict:
    question = state["question"]

    # Build a short history summary for the router
    history_snippet = ""
    if state.get("messages"):
        recent = state["messages"][-4:]  # last 2 turns
        history_snippet = "\n".join(
            f"{m.type.upper()}: {m.content[:200]}" for m in recent
        )

    prompt = f"Conversation history:\n{history_snippet}\n\nUser question: {question}"

    response = _get_llm().invoke([
        SystemMessage(content=_SYSTEM),
        HumanMessage(content=prompt)
    ])

    try:
        # Strip markdown fences if present
        raw = response.content.strip().strip("```json").strip("```").strip()
        parsed = json.loads(raw)
    except Exception:
        parsed = {"ticker_filter": [], "needs_retrieval": True, "route": "retrieve", "reason": "parse error"}

    output = {
        "ticker_filter": parsed.get("ticker_filter", []),
        "needs_retrieval": parsed.get("needs_retrieval", True),
        "route": parsed.get("route", "retrieve"),
    }
    # Intermediate eval — stored in state for UI display
    eval_result = eval_conversation_agent({**state, **output})
    return {**output, "eval_conversation": eval_result.to_dict()}
