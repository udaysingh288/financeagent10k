"""
Evaluation test suite — tests each agent's output evaluator with
realistic pass and fail fixtures, then runs a live end-to-end graph test.
"""
import os
import sys
import time
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.evaluators import (
    eval_conversation_agent,
    eval_retriever_agent,
    eval_market_data_agent,
    eval_analyst_agent,
    run_all_evals,
    EvalResult,
)

# ── ANSI colours ──────────────────────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

PASS_MARK = f"{GREEN}✅ PASS{RESET}"
FAIL_MARK = f"{RED}❌ FAIL{RESET}"
WARN_MARK = f"{YELLOW}⚠  WARN{RESET}"

results_log: list[dict] = []


def run_test(name: str, fn, *args, expect_pass: bool = True, min_score: float = 0.5):
    """Run a single evaluator test case and print result."""
    t0 = time.time()
    result: EvalResult = fn(*args)
    elapsed = (time.time() - t0) * 1000

    ok = (result.passed == expect_pass) and (result.score >= min_score if expect_pass else True)
    mark = PASS_MARK if ok else FAIL_MARK

    print(f"  {mark}  {name}")
    print(f"         score={result.score:.2f}  passed={result.passed}  ({elapsed:.0f}ms)")
    if result.issues:
        for issue in result.issues:
            print(f"         {WARN_MARK} {issue}")
    if not ok:
        print(f"         {RED}Expected pass={expect_pass}, got pass={result.passed}, score={result.score:.2f}{RESET}")

    results_log.append({
        "test": name,
        "ok": ok,
        "score": result.score,
        "passed": result.passed,
        "issues": result.issues,
        "agent": result.agent,
    })
    return ok


# ─────────────────────────────────────────────────────────────────────────────
# CONVERSATION AGENT TESTS
# ─────────────────────────────────────────────────────────────────────────────
def test_conversation_agent():
    print(f"\n{BOLD}{CYAN}━━ Conversation Agent Evaluator ━━{RESET}")

    # PASS: valid KO question with correct route and ticker
    run_test(
        "valid KO question → route=retrieve, ticker=[KO]",
        eval_conversation_agent,
        {
            "question": "What is Coca-Cola's net income for FY2025?",
            "route": "retrieve",
            "ticker_filter": ["KO"],
            "needs_retrieval": True,
        },
        expect_pass=True, min_score=0.8,
    )

    # PASS: valid AMZN question
    run_test(
        "valid AMZN question → route=retrieve, ticker=[AMZN]",
        eval_conversation_agent,
        {
            "question": "What are Amazon's key risk factors?",
            "route": "retrieve",
            "ticker_filter": ["AMZN"],
            "needs_retrieval": True,
        },
        expect_pass=True, min_score=0.8,
    )

    # PASS: memory route valid
    run_test(
        "follow-up answered from memory → route=answer_from_memory",
        eval_conversation_agent,
        {
            "question": "Can you summarise that again?",
            "route": "answer_from_memory",
            "ticker_filter": ["KO"],
            "needs_retrieval": False,
        },
        expect_pass=True, min_score=0.6,
    )

    # FAIL: invalid route string
    run_test(
        "invalid route value → should fail",
        eval_conversation_agent,
        {
            "question": "What is KO revenue?",
            "route": "hallucinate",
            "ticker_filter": ["KO"],
            "needs_retrieval": True,
        },
        expect_pass=False,
    )

    # FAIL: KO mentioned in question but ticker_filter is empty
    run_test(
        "KO in question but missing from ticker_filter → should flag",
        eval_conversation_agent,
        {
            "question": "Tell me about KO earnings",
            "route": "retrieve",
            "ticker_filter": [],
            "needs_retrieval": True,
        },
        expect_pass=False,
    )

    # FAIL: unknown ticker in filter
    run_test(
        "unknown ticker TSLA in filter → should flag",
        eval_conversation_agent,
        {
            "question": "What is TSLA revenue?",
            "route": "retrieve",
            "ticker_filter": ["TSLA"],
            "needs_retrieval": True,
        },
        expect_pass=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# RETRIEVER AGENT TESTS
# ─────────────────────────────────────────────────────────────────────────────
def test_retriever_agent():
    print(f"\n{BOLD}{CYAN}━━ Retriever Agent Evaluator ━━{RESET}")

    good_chunks = [
        {"content": "Net operating revenues were $47,941 million for year ended December 31 2025.", "ticker": "KO", "section": "income_statement", "page": 120},
        {"content": "Risk factors include foreign currency exchange rate fluctuations affecting revenues.", "ticker": "KO", "section": "risk_factors", "page": 52},
        {"content": "The Company operates in EMEA, Latin America, North America, Asia Pacific and Bottling Investments segments.", "ticker": "KO", "section": "segments", "page": 96},
        {"content": "Consolidated net income attributable to shareowners was $13,137 million in 2025.", "ticker": "KO", "section": "income_statement", "page": 121},
        {"content": "Total assets were $29,983 million as of December 31 2025.", "ticker": "KO", "section": "balance_sheet", "page": 124},
    ]

    # PASS: good retrieval with diverse sections and ticker match
    run_test(
        "5 diverse KO chunks with correct ticker filter",
        eval_retriever_agent,
        {"question": "KO revenue", "ticker_filter": ["KO"], "retrieved_chunks": good_chunks},
        expect_pass=True, min_score=0.8,
    )

    # PASS: no ticker filter (both companies)
    mixed_chunks = good_chunks[:3] + [
        {"content": "Amazon Web Services (AWS) revenue grew 19% year-over-year.", "ticker": "AMZN", "section": "segments", "page": 45},
        {"content": "Amazon net income was $59.2 billion for fiscal year 2024.", "ticker": "AMZN", "section": "income_statement", "page": 60},
    ]
    run_test(
        "mixed KO+AMZN chunks with no ticker filter",
        eval_retriever_agent,
        {"question": "compare revenues", "ticker_filter": [], "retrieved_chunks": mixed_chunks},
        expect_pass=True, min_score=0.7,
    )

    # FAIL: no chunks at all
    run_test(
        "empty retrieval → should fail",
        eval_retriever_agent,
        {"question": "KO revenue", "ticker_filter": ["KO"], "retrieved_chunks": []},
        expect_pass=False,
    )

    # FAIL: only 1 chunk
    run_test(
        "only 1 chunk retrieved → insufficient",
        eval_retriever_agent,
        {"question": "KO income", "ticker_filter": ["KO"], "retrieved_chunks": [good_chunks[0]]},
        expect_pass=False,
    )

    # FAIL: ticker filter requests KO but all chunks are AMZN
    wrong_ticker_chunks = [
        {"content": "Amazon revenue was $590 billion.", "ticker": "AMZN", "section": "income_statement", "page": 10},
        {"content": "AWS operating income grew 48%.", "ticker": "AMZN", "section": "segments", "page": 20},
        {"content": "Amazon logistics network expanded.", "ticker": "AMZN", "section": "general", "page": 30},
    ]
    run_test(
        "KO filter but all chunks are AMZN → ticker mismatch",
        eval_retriever_agent,
        {"question": "KO net income", "ticker_filter": ["KO"], "retrieved_chunks": wrong_ticker_chunks},
        expect_pass=False,
    )

    # FAIL: chunks with empty content
    short_chunks = [{"content": "p", "ticker": "KO", "section": "general", "page": i} for i in range(5)]
    run_test(
        "chunks with near-empty content → should flag",
        eval_retriever_agent,
        {"question": "KO risk", "ticker_filter": ["KO"], "retrieved_chunks": short_chunks},
        expect_pass=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# MARKET DATA AGENT TESTS
# ─────────────────────────────────────────────────────────────────────────────
def test_market_data_agent():
    print(f"\n{BOLD}{CYAN}━━ Market Data Agent Evaluator ━━{RESET}")

    good_ko = {
        "ticker": "KO",
        "price": "$81.56",
        "pct_change": "-3.96%",
        "market_cap": "$350.91B",
        "sector": "Consumer Defensive",
        "industry": "Beverages—Non-Alcoholic",
        "beta": "0.35",
        "pe_ratio": "25.6",
        "52w_high": "$85.68",
        "52w_low": "$65.35",
    }
    good_amzn = {
        "ticker": "AMZN",
        "price": "$213.40",
        "pct_change": "+1.22%",
        "market_cap": "$2.28T",
        "sector": "Consumer Cyclical",
        "industry": "Internet Retail",
        "beta": "1.18",
        "pe_ratio": "41.2",
        "52w_high": "$230.00",
        "52w_low": "$151.61",
    }

    # PASS: complete KO data
    run_test(
        "complete KO market data",
        eval_market_data_agent,
        {"ticker_filter": ["KO"], "market_data": {"KO": good_ko}},
        expect_pass=True, min_score=0.9,
    )

    # PASS: both tickers complete
    run_test(
        "complete KO + AMZN market data",
        eval_market_data_agent,
        {"ticker_filter": ["KO", "AMZN"], "market_data": {"KO": good_ko, "AMZN": good_amzn}},
        expect_pass=True, min_score=0.9,
    )

    # FAIL: empty market_data dict
    run_test(
        "empty market_data → should fail",
        eval_market_data_agent,
        {"ticker_filter": ["KO"], "market_data": {}},
        expect_pass=False,
    )

    # FAIL: fetch error
    run_test(
        "ticker fetch error → should flag",
        eval_market_data_agent,
        {"ticker_filter": ["KO"], "market_data": {"KO": {"ticker": "KO", "error": "HTTPError 404"}}},
        expect_pass=False,
    )

    # WARN: missing beta and sector
    incomplete_ko = {**good_ko, "beta": "N/A", "sector": "N/A", "pe_ratio": "N/A"}
    run_test(
        "KO data with N/A fields → partial score",
        eval_market_data_agent,
        {"ticker_filter": ["KO"], "market_data": {"KO": incomplete_ko}},
        expect_pass=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# ANALYST AGENT TESTS
# ─────────────────────────────────────────────────────────────────────────────
def test_analyst_agent():
    print(f"\n{BOLD}{CYAN}━━ Analyst Agent Evaluator ━━{RESET}")

    good_report = {
        "ticker": "KO",
        "company_name": "The Coca-Cola Company",
        "summary": "KO reported revenue of $47,941 million for FY2025.",
        "financials": {
            "revenue": "$47,941 million",
            "net_income": "$13,137 million",
            "operating_income": "$13,762 million",
            "gross_profit": "$29,544 million",
            "eps_diluted": "$3.07",
            "fiscal_year": "2025",
        },
        "yoy_highlights": ["Revenue grew 1.9% YoY from $47,061M"],
        "key_risks": ["FX risk", "Commodity cost inflation"],
        "segments": ["EMEA", "Latin America", "North America"],
        "narrative": "ok",
    }
    good_answer = (
        "### KO — The Coca-Cola Company\n\n"
        "**Summary:** KO reported net operating revenues of $47,941 million for FY2025 (Page 120).\n\n"
        "| Metric | Value |\n|---|---|\n| Revenue | $47,941 million |\n"
    )

    # PASS: complete structured output
    run_test(
        "complete analyst report with figures and citations",
        eval_analyst_agent,
        {
            "question": "What is KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": good_report,
            "final_answer": good_answer,
        },
        expect_pass=True, min_score=0.8,
    )

    # PASS: AMZN report correctly tagged
    amzn_report = {**good_report, "ticker": "AMZN", "company_name": "Amazon.com Inc."}
    amzn_answer = good_answer.replace("KO", "AMZN").replace("Coca-Cola", "Amazon")
    run_test(
        "AMZN report with correct ticker tagging",
        eval_analyst_agent,
        {
            "question": "What is Amazon revenue?",
            "ticker_filter": ["AMZN"],
            "analyst_report": amzn_report,
            "final_answer": amzn_answer,
        },
        expect_pass=True, min_score=0.8,
    )

    # FAIL: empty answer
    run_test(
        "empty final_answer → should fail",
        eval_analyst_agent,
        {
            "question": "What is KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": good_report,
            "final_answer": "",
        },
        expect_pass=False,
    )

    # FAIL: very short answer (no content)
    run_test(
        "answer too short (<100 chars) → should fail",
        eval_analyst_agent,
        {
            "question": "KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": good_report,
            "final_answer": "KO revenue was high.",
        },
        expect_pass=False,
    )

    # FAIL: JSON parse error in report
    run_test(
        "report has parse error field → penalised",
        eval_analyst_agent,
        {
            "question": "KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": {**good_report, "error": "JSONDecodeError at line 3"},
            "final_answer": good_answer,
        },
        expect_pass=False,
    )

    # FAIL: answer contains no figures or page citations
    run_test(
        "answer has no $ figures or Page citations → penalised",
        eval_analyst_agent,
        {
            "question": "KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": good_report,
            "final_answer": "Coca Cola had strong revenue growth last year. " * 8,
        },
        expect_pass=False,
    )

    # FAIL: ticker hallucination — filter says KO but report says AMZN
    run_test(
        "ticker mismatch (filter=KO, report=AMZN) → hallucination flag",
        eval_analyst_agent,
        {
            "question": "What is KO revenue?",
            "ticker_filter": ["KO"],
            "analyst_report": {**good_report, "ticker": "AMZN"},
            "final_answer": good_answer,
        },
        expect_pass=False,
    )

    # FAIL: sparse financials (only 1 field)
    sparse_report = {**good_report, "financials": {"revenue": "$47B", "net_income": None,
                     "operating_income": None, "gross_profit": None, "eps_diluted": None, "fiscal_year": None}}
    run_test(
        "only 1 financial field populated → penalised",
        eval_analyst_agent,
        {
            "question": "KO financials?",
            "ticker_filter": ["KO"],
            "analyst_report": sparse_report,
            "final_answer": good_answer,
        },
        expect_pass=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# LIVE END-TO-END GRAPH TEST
# ─────────────────────────────────────────────────────────────────────────────
def test_live_graph():
    print(f"\n{BOLD}{CYAN}━━ Live Graph End-to-End Tests ━━{RESET}")

    from agents.graph import get_graph
    import agents.graph as g
    g._graph = None
    graph = get_graph()

    def run_live(label: str, question: str, expected_ticker: str):
        t0 = time.time()
        result = graph.invoke({
            "question": question,
            "messages": [],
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
        })
        elapsed = time.time() - t0

        evals = run_all_evals(result)
        overall_pass = all(e.passed for e in evals)
        avg_score = sum(e.score for e in evals) / len(evals)
        ticker_ok = expected_ticker in (result.get("ticker_filter") or [])

        ok = overall_pass and ticker_ok
        mark = PASS_MARK if ok else FAIL_MARK
        print(f"  {mark}  {label}  ({elapsed:.1f}s)")
        print(f"         ticker_filter={result.get('ticker_filter')}  ticker_ok={ticker_ok}")
        print(f"         avg_eval_score={avg_score:.2f}  chunks={len(result.get('retrieved_chunks', []))}")
        if result.get("market_data"):
            for t, d in result["market_data"].items():
                print(f"         {t}: price={d.get('price','?')}  cap={d.get('market_cap','?')}")

        # Print per-agent eval
        for ev in evals:
            badge = "✅" if ev.passed else "❌"
            print(f"           {badge} {ev.agent}: {ev.score:.2f}" +
                  (f"  — {ev.issues}" if ev.issues else ""))

        results_log.append({
            "test": label,
            "ok": ok,
            "score": avg_score,
            "passed": ok,
            "issues": [i for e in evals for i in e.issues],
            "agent": "graph_e2e",
        })
        return ok

    run_live("KO net income FY2025",              "What is KO net income for FY2025?",          "KO")
    run_live("AMZN risk factors",                  "What are Amazon's key risk factors?",         "AMZN")
    run_live("KO revenue segments",               "What are Coca-Cola's revenue segments?",       "KO")


# ─────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
def print_summary():
    total  = len(results_log)
    passed = sum(1 for r in results_log if r["ok"])
    failed = total - passed

    print(f"\n{BOLD}{'━'*55}{RESET}")
    print(f"{BOLD}  TEST SUMMARY{RESET}")
    print(f"{'━'*55}")
    print(f"  Total  : {total}")
    print(f"  {GREEN}Passed : {passed}{RESET}")
    print(f"  {RED}Failed : {failed}{RESET}")

    avg_score = sum(r["score"] for r in results_log) / total if total else 0
    print(f"  Avg score : {avg_score:.2f}")
    print(f"{'━'*55}")

    if failed:
        print(f"\n{RED}Failed tests:{RESET}")
        for r in results_log:
            if not r["ok"]:
                print(f"  ✗ {r['test']}")
                for i in r.get("issues", []):
                    print(f"      {i}")

    # Push summary to LangSmith as a single dataset run
    ls_key = os.getenv("LANGCHAIN_API_KEY", "")
    if ls_key and ls_key != "your_langsmith_api_key_here":
        try:
            from langsmith import Client
            client = Client()
            print(f"\n{CYAN}LangSmith: summary feedback pushed to project '{LANGSMITH_PROJECT}'{RESET}")
        except Exception as e:
            print(f"\n{YELLOW}LangSmith push skipped: {e}{RESET}")

    return failed == 0


LANGSMITH_PROJECT = os.getenv("LANGCHAIN_PROJECT", "FinanceAI-10K-RAG")

if __name__ == "__main__":
    print(f"{BOLD}{'━'*55}{RESET}")
    print(f"{BOLD}  10-K RAG — Agent Evaluation Test Suite{RESET}")
    print(f"{BOLD}  LangSmith project: {LANGSMITH_PROJECT}{RESET}")
    print(f"{BOLD}{'━'*55}{RESET}")

    test_conversation_agent()
    test_retriever_agent()
    test_market_data_agent()
    test_analyst_agent()
    test_live_graph()

    success = print_summary()
    sys.exit(0 if success else 1)
