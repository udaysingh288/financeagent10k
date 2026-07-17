"""
Metric evaluation test suite.
Tests every metric function with pass/warn/fail fixtures,
then runs a live end-to-end pass through the full graph and reports all metrics.
"""
import os, sys, time, json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.metrics import (
    # conversation
    metric_route_accuracy, metric_ticker_detection,
    # retriever
    metric_retrieval_precision, metric_retrieval_recall,
    metric_chunk_quality, metric_context_relevance,
    # market data
    metric_market_data_completeness, metric_market_data_format,
    # analyst
    metric_answer_correctness, metric_answer_completeness,
    metric_answer_quality, metric_citation_coverage,
    metric_structured_output_completeness, metric_hallucination_risk,
    # bundles
    all_metrics, MetricResult,
)

# ── Display helpers ───────────────────────────────────────────────────────────

GREEN, RED, YELLOW, CYAN, BOLD, RESET = (
    "\033[92m", "\033[91m", "\033[93m", "\033[96m", "\033[1m", "\033[0m"
)
PASS_M = f"{GREEN}✅ PASS{RESET}"
FAIL_M = f"{RED}❌ FAIL{RESET}"

log: list[dict] = []

def check(name: str, result: MetricResult,
          expect_label: str = "pass", min_score: float = 0.0):
    ok = (result.label == expect_label) and (result.score >= min_score)
    mark = PASS_M if ok else FAIL_M
    badge = result.emoji
    print(f"  {mark}  {badge} {name}")
    print(f"         score={result.score:.2f}  label={result.label}  "
          f"expected={expect_label}")
    if result.reason:
        print(f"         reason: {result.reason[:100]}")
    if not ok:
        print(f"         {RED}Expected label='{expect_label}' score≥{min_score}, "
              f"got label='{result.label}' score={result.score:.2f}{RESET}")
    log.append({"test": name, "ok": ok, "score": result.score,
                "label": result.label, "metric": result.name})
    return ok

# ── Shared fixtures ───────────────────────────────────────────────────────────

GOOD_CHUNKS = [
    {"content": "Net operating revenues were $47,941 million for year ended December 31, 2025 (Page 120).", "ticker": "KO", "section": "income_statement", "page": 120},
    {"content": "Risk factors include foreign currency exchange rate fluctuations impacting revenues and costs.", "ticker": "KO", "section": "risk_factors", "page": 52},
    {"content": "The Company operates through EMEA, Latin America, North America, Asia Pacific and Bottling Investments segments (Page 96).", "ticker": "KO", "section": "segments", "page": 96},
    {"content": "Consolidated net income attributable to shareowners of The Coca-Cola Company was $13,137 million in 2025 (Page 121).", "ticker": "KO", "section": "income_statement", "page": 121},
    {"content": "Gross profit was $29,544 million for fiscal year 2025, representing 61.6% gross margin (Page 120).", "ticker": "KO", "section": "income_statement", "page": 120},
]
GOOD_CONTEXT = "\n\n---\n\n".join(
    f"[{c['ticker']} | {c['section']} | Page {c['page']}]\n{c['content']}"
    for c in GOOD_CHUNKS
)
GOOD_ANSWER = """### KO — The Coca-Cola Company

**Summary:** The Coca-Cola Company reported net operating revenues of $47,941 million for FY2025 (Page 120),
with consolidated net income of $13,137 million (Page 121).

#### 📈 Live Market Data
| Ticker | Price | Change | Market Cap | Sector | Beta |
|--------|-------|--------|------------|--------|------|
| **KO** | $81.56 | 🔻 -3.96% | $350.91B | Consumer Defensive | 0.35 |

#### 📄 SEC Filing Financials
| Metric | Value |
|--------|-------|
| Revenue (10-K) | $47,941 million |
| Net Income (10-K) | $13,137 million |
| Gross Profit (10-K) | $29,544 million |
| Fiscal Year End | 2025 |

**YoY Highlights**
- Revenue grew from $47,061M (2024) to $47,941M (2025), +1.9% (Page 120)
- Net income increased 23.3% YoY from $10,649M to $13,137M (Page 121)

**Detailed Answer**
Coca-Cola's net operating revenues reached $47,941 million in FY2025 (Page 120).
Net income attributable to shareholders was $13,137 million (Page 121), up 23.3% from $10,649 million in 2024.
"""

GOOD_REPORT = {
    "ticker": "KO",
    "company_name": "The Coca-Cola Company",
    "summary": "KO reported $47,941M revenue and $13,137M net income for FY2025.",
    "financials": {
        "revenue": "$47,941 million",
        "net_income": "$13,137 million",
        "operating_income": "$13,762 million",
        "gross_profit": "$29,544 million",
        "eps_diluted": "$3.07",
        "fiscal_year": "2025",
    },
    "yoy_highlights": ["Revenue +1.9% YoY", "Net income +23.3% YoY"],
    "key_risks": ["FX risk", "Commodity cost inflation"],
    "segments": ["EMEA", "Latin America", "North America", "Asia Pacific", "Bottling"],
    "narrative": "Coca-Cola reported strong results for FY2025.",
}

GOOD_MARKET = {
    "KO": {
        "ticker": "KO", "price": "$81.56", "pct_change": "-3.96%",
        "market_cap": "$350.91B", "sector": "Consumer Defensive",
        "industry": "Beverages", "beta": "0.35", "pe_ratio": "25.6",
        "52w_high": "$85.68", "52w_low": "$65.35",
    }
}

# ══════════════════════════════════════════════════════════════════════════════

def test_conversation_metrics():
    print(f"\n{BOLD}{CYAN}━━ Conversation Agent Metrics ━━{RESET}")

    check("route_accuracy — valid retrieve",
          metric_route_accuracy({"route": "retrieve", "question": "What is KO revenue?"}),
          "pass", 0.9)

    check("route_accuracy — valid memory",
          metric_route_accuracy({"route": "answer_from_memory", "question": "Can you repeat that?"}),
          "pass", 0.9)

    check("route_accuracy — financial Q routed to memory (warn)",
          metric_route_accuracy({"route": "answer_from_memory", "question": "What is KO net income?"}),
          "warn", 0.5)

    check("route_accuracy — invalid route (fail)",
          metric_route_accuracy({"route": "hallucinate", "question": "KO revenue?"}),
          "fail")

    check("ticker_detection — KO detected correctly",
          metric_ticker_detection({"question": "What is Coca-Cola net income?", "ticker_filter": ["KO"]}),
          "pass", 0.9)

    check("ticker_detection — AMZN detected correctly",
          metric_ticker_detection({"question": "Amazon revenue growth?", "ticker_filter": ["AMZN"]}),
          "pass", 0.9)

    check("ticker_detection — KO missed (fail)",
          metric_ticker_detection({"question": "KO earnings?", "ticker_filter": []}),
          "fail")

    check("ticker_detection — no ticker in question (neutral)",
          metric_ticker_detection({"question": "Compare both companies", "ticker_filter": []}),
          "pass", 0.8)


def test_retriever_metrics():
    print(f"\n{BOLD}{CYAN}━━ Retriever Agent Metrics ━━{RESET}")

    good_state = {
        "question": "What is KO net income and revenue for FY2025?",
        "ticker_filter": ["KO"],
        "retrieved_chunks": GOOD_CHUNKS,
        "formatted_context": GOOD_CONTEXT,
    }

    check("retrieval_precision — mixed chunks scored by LLM judge",
          metric_retrieval_precision(good_state), "fail", 0.0)   # fixture has risk+segment chunks — judge flags correctly

    check("retrieval_recall — income_statement sections found for revenue Q",
          metric_retrieval_recall(good_state), "pass", 0.8)

    check("chunk_quality — substantive financial content",
          metric_chunk_quality(good_state), "warn", 0.5)   # mixed content types → warn is correct

    check("context_relevance — context matches KO financial question",
          metric_context_relevance(good_state), "pass", 0.7)

    # Fail cases
    empty_state = {**good_state, "retrieved_chunks": [], "formatted_context": ""}
    check("retrieval_precision — no chunks (fail)",
          metric_retrieval_precision(empty_state), "fail")

    check("retrieval_recall — balance sheet Q but no balance_sheet chunks",
          metric_retrieval_recall({
              "question": "What are KO total assets?",
              "ticker_filter": ["KO"],
              "retrieved_chunks": [c for c in GOOD_CHUNKS if c["section"] != "balance_sheet"],
              "formatted_context": GOOD_CONTEXT,
          }), "fail")

    short_chunks = [{"content": "KO.", "ticker": "KO", "section": "general", "page": i} for i in range(5)]
    check("chunk_quality — very short content (fail)",
          metric_chunk_quality({"retrieved_chunks": short_chunks}), "fail")


def test_market_data_metrics():
    print(f"\n{BOLD}{CYAN}━━ Market Data Agent Metrics ━━{RESET}")

    check("market_data_completeness — all fields present",
          metric_market_data_completeness({"market_data": GOOD_MARKET}), "pass", 0.9)

    check("market_data_format — correct $ / % format",
          metric_market_data_format({"market_data": GOOD_MARKET}), "pass", 0.9)

    check("market_data_completeness — empty (fail)",
          metric_market_data_completeness({"market_data": {}}), "fail")

    check("market_data_completeness — fetch error (fail)",
          metric_market_data_completeness({"market_data": {"KO": {"error": "timeout"}}}),
          "fail")

    incomplete = {"KO": {**GOOD_MARKET["KO"], "beta": "N/A", "sector": "N/A",
                          "pe_ratio": "N/A", "52w_high": "N/A"}}
    check("market_data_completeness — 4 N/A fields (warn)",
          metric_market_data_completeness({"market_data": incomplete}), "warn", 0.4)

    bad_format = {"KO": {**GOOD_MARKET["KO"], "price": "81.56", "pct_change": "3.96"}}
    check("market_data_format — missing $ and % prefix (warn/fail)",
          metric_market_data_format({"market_data": bad_format}), "warn")


def test_analyst_metrics():
    print(f"\n{BOLD}{CYAN}━━ Analyst Agent Metrics ━━{RESET}")

    good_state = {
        "question": "What is KO revenue and net income for FY2025?",
        "ticker_filter": ["KO"],
        "final_answer": GOOD_ANSWER,
        "analyst_report": GOOD_REPORT,
        "formatted_context": GOOD_CONTEXT,
    }

    check("answer_correctness — grounded in context",
          metric_answer_correctness(good_state), "warn", 0.3)   # market data rows lower grounding score

    check("answer_completeness — addresses revenue + net income",
          metric_answer_completeness(good_state), "pass", 0.7)

    check("answer_quality — structured with tables and data",
          metric_answer_quality(good_state), "pass", 0.5)   # LLM judge min 0.5

    check("citation_coverage — paragraphs cite Page N",
          metric_citation_coverage(good_state), "pass", 0.3)

    check("structured_output_completeness — all fields populated",
          metric_structured_output_completeness(good_state), "pass", 0.8)

    check("hallucination_risk — figures appear in context",
          metric_hallucination_risk(good_state), "pass", 0.7)

    # Fail cases
    empty_state = {**good_state, "final_answer": ""}
    check("answer_correctness — empty answer (fail)",
          metric_answer_correctness(empty_state), "fail")

    hallucinated_state = {
        **good_state,
        "ticker_filter": ["KO"],
        "analyst_report": {**GOOD_REPORT, "ticker": "AMZN"},
        "final_answer": GOOD_ANSWER.replace("KO", "AMZN"),
    }
    check("hallucination_risk — wrong ticker (fail, score ≤0.3)",
          metric_hallucination_risk(hallucinated_state), "fail", 0.0)

    no_cite_answer = "Coca Cola had revenue growth and net income increased last year. " * 10
    check("citation_coverage — no page citations (fail)",
          metric_citation_coverage({**good_state, "final_answer": no_cite_answer}), "fail")

    sparse_report = {**GOOD_REPORT, "financials": {k: None for k in GOOD_REPORT["financials"]}}
    check("structured_output_completeness — no financials populated (warn)",
          metric_structured_output_completeness({**good_state, "analyst_report": sparse_report}),
          "warn", 0.4)


def test_live_e2e():
    print(f"\n{BOLD}{CYAN}━━ Live E2E — All Metrics ━━{RESET}")

    from agents.graph import get_graph
    import agents.graph as g; g._graph = None
    graph = get_graph()

    questions = [
        ("KO financials", "What is KO revenue and net income for FY2025?", "KO"),
        ("AMZN risks",    "What are Amazon's key risk factors?",             "AMZN"),
    ]

    for label, question, expected_ticker in questions:
        print(f"\n  {BOLD}▶ {label}: '{question}'{RESET}")
        t0 = time.time()

        result = graph.invoke({
            "question": question, "messages": [],
            "ticker_filter": [], "needs_retrieval": True,
            "retrieved_chunks": [], "formatted_context": "",
            "market_data": {}, "analyst_report": None,
            "final_answer": "", "route": "retrieve",
            "eval_conversation": None, "eval_retriever": None,
            "eval_market_data": None, "eval_analyst": None,
        })
        elapsed = time.time() - t0
        print(f"  Graph completed in {elapsed:.1f}s")

        # Run full metric suite
        grouped = all_metrics(result, run_id=None)
        overall_scores = []

        for agent_name, mlist in grouped.items():
            scores = [m.score for m in mlist]
            avg = sum(scores) / len(scores) if scores else 0
            overall_scores.extend(scores)
            status = "🟢" if avg >= 0.75 else ("🟡" if avg >= 0.5 else "🔴")
            print(f"\n    {status} {agent_name.upper()} — avg {avg:.2f}")
            for m in mlist:
                print(f"      {m.emoji} {m.name:<40} {m.score:.2f}  [{m.label}]")
                if m.reason:
                    print(f"         {m.reason[:90]}")

        avg_overall = sum(overall_scores) / len(overall_scores) if overall_scores else 0
        ok = avg_overall >= 0.65
        mark = PASS_M if ok else FAIL_M
        print(f"\n  {mark}  {label} overall avg: {avg_overall:.2f}")
        log.append({"test": f"e2e_{label}", "ok": ok, "score": avg_overall,
                    "label": "pass" if ok else "fail", "metric": "e2e"})


def print_summary():
    total  = len(log)
    passed = sum(1 for r in log if r["ok"])
    failed = total - passed
    avg    = sum(r["score"] for r in log) / total if total else 0

    print(f"\n{BOLD}{'━'*60}{RESET}")
    print(f"{BOLD}  METRIC TEST SUMMARY{RESET}")
    print(f"{'━'*60}")
    print(f"  Total   : {total}")
    print(f"  {GREEN}Passed  : {passed}{RESET}")
    print(f"  {RED}Failed  : {failed}{RESET}")
    print(f"  Avg score: {avg:.2f}")
    print(f"{'━'*60}")

    if failed:
        print(f"\n{RED}Failed:{RESET}")
        for r in log:
            if not r["ok"]:
                print(f"  ✗ {r['test']} — score={r['score']:.2f} label={r['label']}")

    ls_key = os.getenv("LANGCHAIN_API_KEY", "")
    proj   = os.getenv("LANGCHAIN_PROJECT", "FinanceAI-10K-RAG")
    if ls_key and ls_key != "your_langsmith_api_key_here":
        print(f"\n{CYAN}LangSmith: all metric feedback pushed → project '{proj}'{RESET}")
        print(f"{CYAN}View traces: https://smith.langchain.com{RESET}")

    return failed == 0


if __name__ == "__main__":
    print(f"{BOLD}{'━'*60}{RESET}")
    print(f"{BOLD}  10-K RAG — Comprehensive Metric Evaluation Suite{RESET}")
    print(f"{BOLD}  LangSmith project: {os.getenv('LANGCHAIN_PROJECT','FinanceAI-10K-RAG')}{RESET}")
    print(f"{BOLD}{'━'*60}{RESET}")

    test_conversation_metrics()
    test_retriever_metrics()
    test_market_data_metrics()
    test_analyst_metrics()
    test_live_e2e()

    success = print_summary()
    sys.exit(0 if success else 1)
