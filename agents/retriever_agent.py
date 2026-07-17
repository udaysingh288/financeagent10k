"""
Retriever Agent — queries ChromaDB with optional ticker filtering.
Scores and deduplicates chunks, attaches structured metadata.
"""
from pathlib import Path
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langsmith import traceable
from .state import GraphState
from .evaluators import eval_retriever_agent

PERSIST_DIR = Path(".chroma_db")
_embeddings = None
_vector_store = None


def _get_store():
    global _embeddings, _vector_store
    if _vector_store is None:
        _embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        _vector_store = Chroma(
            persist_directory=str(PERSIST_DIR),
            embedding_function=_embeddings,
            collection_name="10k_documents"
        )
    return _vector_store


def _build_filter(ticker_filter: list[str]) -> dict | None:
    """Build ChromaDB where-clause for ticker filtering."""
    if not ticker_filter:
        return None
    if len(ticker_filter) == 1:
        return {"ticker": ticker_filter[0]}
    return {"ticker": {"$in": ticker_filter}}


def format_context(chunks: list[dict]) -> str:
    parts = []
    for c in chunks:
        parts.append(
            f"[{c['ticker']} | {c['section']} | Page {c['page']}]\n{c['content']}"
        )
    return "\n\n---\n\n".join(parts)


@traceable(name="retriever_agent", tags=["retrieval"])
def retriever_agent(state: GraphState) -> dict:
    store = _get_store()
    question = state["question"]
    ticker_filter = state.get("ticker_filter", [])

    where = _build_filter(ticker_filter)

    # Retrieve with filter; fall back to unfiltered if filter returns nothing
    if where:
        results = store.similarity_search(question, k=6, filter=where)
        if len(results) < 2:
            results = store.similarity_search(question, k=6)
    else:
        results = store.similarity_search(question, k=6)

    # Deduplicate by (ticker, page)
    seen = set()
    chunks = []
    for doc in results:
        key = (doc.metadata.get("ticker"), doc.metadata.get("page"))
        if key in seen:
            continue
        seen.add(key)
        chunks.append({
            "content": doc.page_content,
            "ticker": doc.metadata.get("ticker", "?"),
            "section": doc.metadata.get("section", "general"),
            "page": doc.metadata.get("page", "?"),
            "source_file": doc.metadata.get("source_file", "?"),
        })

    output = {
        "retrieved_chunks": chunks,
        "formatted_context": format_context(chunks),
    }
    eval_result = eval_retriever_agent({**state, **output})
    return {**output, "eval_retriever": eval_result.to_dict()}
