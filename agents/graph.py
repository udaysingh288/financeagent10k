"""
LangGraph multi-agent graph.

Flow:
  START
    └─► conversation_agent  (router)
          ├─ route="retrieve"           ─► retriever_agent ─► market_data_agent ─► analyst_agent ─► END
          ├─ route="answer_from_memory" ─►                     market_data_agent ─► analyst_agent ─► END
          └─ route="clarify"            ─►                     market_data_agent ─► analyst_agent ─► END
"""
from langgraph.graph import StateGraph, END
from .state import GraphState
from .conversation_agent import conversation_agent
from .retriever_agent import retriever_agent
from .market_data_agent import market_data_agent
from .analyst_agent import analyst_agent


def _route(state: GraphState) -> str:
    return "retrieve" if state.get("route", "retrieve") == "retrieve" else "market_data"


def build_graph() -> StateGraph:
    graph = StateGraph(GraphState)

    graph.add_node("conversation_agent", conversation_agent)
    graph.add_node("retriever_agent", retriever_agent)
    graph.add_node("market_data_agent", market_data_agent)
    graph.add_node("analyst_agent", analyst_agent)

    graph.set_entry_point("conversation_agent")

    graph.add_conditional_edges(
        "conversation_agent",
        _route,
        {
            "retrieve":    "retriever_agent",
            "market_data": "market_data_agent",
        }
    )

    graph.add_edge("retriever_agent", "market_data_agent")
    graph.add_edge("market_data_agent", "analyst_agent")
    graph.add_edge("analyst_agent", END)

    return graph.compile()


# Singleton compiled graph
_graph = None

def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph
