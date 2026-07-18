import os
import streamlit as st
from pathlib import Path
from langchain_core.messages import HumanMessage, AIMessage

from agents.graph import get_graph
from agents.evaluators import run_all_evals

# Load environment variables from .env (local) or Streamlit Secrets (cloud)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DATA_DIR = Path("data")
LANGSMITH_PROJECT = st.secrets.get("LANGCHAIN_PROJECT", os.getenv("LANGCHAIN_PROJECT", "FinanceAI-10K-RAG"))
LANGSMITH_BASE = "https://smith.langchain.com"

# Verify API key is available
def check_api_key():
    """Check if ANTHROPIC_API_KEY is configured."""
    api_key = st.secrets.get("ANTHROPIC_API_KEY", os.getenv("ANTHROPIC_API_KEY", ""))
    if not api_key:
        st.error("""
        ⚠️ **ANTHROPIC_API_KEY not configured**

        **For Streamlit Cloud:**
        1. Go to app dashboard → Settings → Secrets
        2. Paste: `ANTHROPIC_API_KEY = "sk-ant-..."`
        3. Click Save

        **For local development:**
        1. Create/update `.env` file
        2. Add: `ANTHROPIC_API_KEY=sk-ant-...`
        3. Restart app
        """)
        return False
    return True


def ensure_index_exists():
    """Auto-index documents if ChromaDB is empty."""
    from pathlib import Path
    chroma_db = Path(".chroma_db")

    if not chroma_db.exists() or not list(chroma_db.glob("*.sqlite3")):
        st.info("📚 Indexing documents for the first time... (this may take 1-2 minutes)")
        try:
            from index_documents import index_documents
            index_documents()
            st.success("✓ Documents indexed successfully!")
        except Exception as e:
            st.error(f"Error indexing documents: {str(e)}")


def init_session():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "graph_messages" not in st.session_state:
        st.session_state.graph_messages = []
    if "last_evals" not in st.session_state:
        st.session_state.last_evals = []
    if "last_run_id" not in st.session_state:
        st.session_state.last_run_id = None


def render_sidebar():
    with st.sidebar:
        st.title("📊 10-K RAG Analyzer")
        st.markdown("---")

        st.subheader("📁 Indexed Documents")
        for pdf in DATA_DIR.glob("*.pdf"):
            st.markdown(f"• **{pdf.stem.upper()}** — `{pdf.name}`")

        st.markdown("---")
        st.markdown(f"**Conversation turns:** {len(st.session_state.messages) // 2}")

        if st.button("🗑 Clear Conversation", use_container_width=True):
            st.session_state.messages = []
            st.session_state.graph_messages = []
            st.session_state.last_evals = []
            st.rerun()

        if st.button("🔄 Re-index Documents", use_container_width=True):
            import shutil
            chroma = Path(".chroma_db")
            if chroma.exists():
                shutil.rmtree(chroma)
            st.success("Index cleared. Restart the app to re-index.")

        st.markdown("---")
        st.markdown("""
**Agent pipeline:**
1. 🧭 **Conversation Agent** — routes & detects ticker
2. 🔍 **Retriever Agent** — fetches relevant chunks
3. 📈 **Market Data Agent** — live yfinance price/metrics
4. 📊 **Analyst Agent** — structured report + Pydantic validation

**Try asking:**
- What is KO's net income for FY2025?
- Compare Amazon and Coca-Cola revenues
- What are the key risks for AMZN?
- What segments does Coca-Cola operate in?
- Follow up: How does that compare to last year?
        """)

        # LangSmith link
        ls_key = st.secrets.get("LANGCHAIN_API_KEY", os.getenv("LANGCHAIN_API_KEY", ""))
        if ls_key and ls_key not in ("", "your_langsmith_api_key_here"):
            st.markdown("---")
            st.markdown(f"**[🔭 LangSmith Dashboard]({LANGSMITH_BASE}/o/projects)**")


def _score_badge(score: float, passed: bool) -> str:
    if passed and score >= 0.9:
        return "🟢"
    if passed:
        return "🟡"
    return "🔴"


def render_eval_panel(evals: list[dict]):
    """Render the per-agent eval results as an expandable panel."""
    if not evals:
        return
    with st.expander("🧪 Agent Eval Results (intermediate step testing)", expanded=False):
        cols = st.columns(len(evals))
        for col, ev in zip(cols, evals):
            badge = _score_badge(ev["score"], ev["passed"])
            col.metric(
                label=f"{badge} {ev['agent'].replace('_agent','').title()}",
                value=f"{ev['score']:.0%}",
                delta="PASS" if ev["passed"] else "FAIL",
                delta_color="normal" if ev["passed"] else "inverse",
            )

        st.markdown("---")
        for ev in evals:
            badge = _score_badge(ev["score"], ev["passed"])
            st.markdown(f"**{badge} {ev['agent']}** — score `{ev['score']:.2f}`")
            if ev["issues"]:
                for issue in ev["issues"]:
                    st.warning(f"⚠ {issue}")
            if ev.get("metadata"):
                with st.expander(f"Metadata — {ev['agent']}", expanded=False):
                    st.json(ev["metadata"])


def render_sources(chunks: list[dict]):
    if not chunks:
        return
    with st.expander("📚 Source Chunks Used"):
        for c in chunks:
            st.markdown(f"**{c['ticker']}** · `{c['section']}` · Page {c['page']}")
            st.caption(c["content"][:280] + "...")
            st.markdown("---")


@st.cache_resource
def get_cached_graph():
    """Cache the graph to avoid rebuilding on every interaction."""
    return get_graph()


def run_graph(question: str) -> tuple[str, list[dict], list[dict]]:
    try:
        graph = get_cached_graph()

        initial_state = {
            "question": question,
            "messages": st.session_state.graph_messages,
            "ticker_filter": [],
            "needs_retrieval": True,
            "retrieved_chunks": [],
            "formatted_context": "",
            "market_data": {},
            "analyst_report": None,
            "final_answer": "",
            "route": "retrieve",
            "eval_conversation": None,
            "eval_retriever": None,
            "eval_market_data": None,
            "eval_analyst": None,
        }

        result = graph.invoke(initial_state)
    except Exception as e:
        st.error(f"""
        ❌ **Error running agent pipeline:**

        {str(e)}

        **Common fixes:**
        - Restart the app: Press R in terminal
        - Check ChromaDB: Run `python index_documents.py`
        - Check API keys: Verify in `.env` or Streamlit Secrets
        """)
        return "Error: Could not generate response", [], []

    answer = result.get("final_answer", "No answer generated.")
    chunks = result.get("retrieved_chunks", [])

    # Collect per-agent eval results stored in state by each node
    evals = [
        r for r in [
            result.get("eval_conversation"),
            result.get("eval_retriever"),
            result.get("eval_market_data"),
            result.get("eval_analyst"),
        ] if r is not None
    ]

    # Also push final feedback to LangSmith (best-effort, run_id not always available)
    run_all_evals(result, run_id=result.get("run_id"))

    st.session_state.graph_messages = list(result.get("messages", [])) + [
        HumanMessage(content=question),
        AIMessage(content=answer),
    ]

    return answer, chunks, evals


def main():
    st.set_page_config(
        page_title="10-K Multi-Agent Analyzer",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Check if API key is configured
    if not check_api_key():
        st.stop()

    # Auto-index documents if needed
    ensure_index_exists()

    init_session()
    render_sidebar()

    st.title("📈 10-K Multi-Agent Financial Analyzer")
    st.caption(
        "LangGraph pipeline · LangSmith observability · per-agent eval scoring · "
        "live market data · conversation memory"
    )

    with st.expander("🔀 Agent Flow", expanded=False):
        st.markdown("""
```
User Question
     │
     ▼
┌──────────────────────┐        Eval: route valid? ticker detected?
│  Conversation Agent  │ ───────────────────────────────────────────►  🧪
└──────────┬───────────┘
           │ conditional edge
     ┌─────┴──────┐
     ▼            ▼
┌──────────┐  (skip if          Eval: ≥3 chunks? ticker match? diverse sections?
│Retriever │   from memory)     ────────────────────────────────────────────────►  🧪
│  Agent   │
└────┬─────┘
     │
     ▼
┌──────────────────┐             Eval: price/cap/beta present? no errors?
│ Market Data Agent│ ────────────────────────────────────────────────────────►  🧪
│   (yfinance)     │
└────┬─────────────┘
     │
     ▼
┌──────────────┐                 Eval: structured fields? cites figures? no hallucination?
│ Analyst Agent│ ────────────────────────────────────────────────────────────────────►  🧪
│  (Claude AI) │
└──────────────┘
     │
     ▼
Formatted Report  +  📊 Eval Panel  +  🔭 LangSmith Trace
```
        """)

    st.markdown("---")

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                if msg.get("evals"):
                    render_eval_panel(msg["evals"])
                if msg.get("chunks"):
                    render_sources(msg["chunks"])

    user_input = st.chat_input("Ask about KO or AMZN 10-K filings...")

    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Running agent pipeline..."):
                answer, chunks, evals = run_graph(user_input)

            st.markdown(answer)
            render_eval_panel(evals)
            render_sources(chunks)

            st.session_state.last_evals = evals
            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "chunks": chunks,
                "evals": evals,
            })


if __name__ == "__main__":
    main()
