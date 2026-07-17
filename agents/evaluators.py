"""
Per-agent output evaluators.
Each evaluator returns an EvalResult and logs feedback to LangSmith.
"""
from dataclasses import dataclass, field
from typing import Any
from langsmith import Client as LangSmithClient

_ls_client = None

def _get_ls_client():
    global _ls_client
    if _ls_client is None:
        try:
            _ls_client = LangSmithClient()
        except Exception:
            _ls_client = False  # LangSmith not configured — skip silently
    return _ls_client if _ls_client else None


@dataclass
class EvalResult:
    agent: str
    passed: bool
    score: float           # 0.0 – 1.0
    issues: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "agent": self.agent,
            "passed": self.passed,
            "score": self.score,
            "issues": self.issues,
            "metadata": self.metadata,
        }


def log_feedback(run_id: str | None, result: EvalResult):
    """Push feedback to LangSmith if a run_id is available."""
    client = _get_ls_client()
    if not client or not run_id:
        return
    try:
        client.create_feedback(
            run_id=run_id,
            key=f"eval_{result.agent}",
            score=result.score,
            comment="; ".join(result.issues) if result.issues else "OK",
            value="pass" if result.passed else "fail",
        )
    except Exception:
        pass  # Never let observability break the pipeline


# ── Agent-specific evaluators ─────────────────────────────────────────────────

def eval_conversation_agent(state: dict) -> EvalResult:
    """Check router output: valid route, valid tickers, route matches question."""
    issues = []
    score = 1.0

    route = state.get("route", "")
    tickers = state.get("ticker_filter", [])
    question = state.get("question", "")

    valid_routes = {"retrieve", "answer_from_memory", "clarify"}
    if route not in valid_routes:
        issues.append(f"Invalid route: '{route}'")
        score -= 0.5

    valid_tickers = {"KO", "AMZN"}
    bad_tickers = [t for t in tickers if t not in valid_tickers]
    if bad_tickers:
        issues.append(f"Unknown tickers: {bad_tickers}")
        score -= 0.3

    # Heuristic: if question mentions KO/coca-cola, ticker_filter should include KO
    q_lower = question.lower()
    if any(k in q_lower for k in ["ko", "coca-cola", "coke"]) and "KO" not in tickers:
        issues.append("KO mention in question but not in ticker_filter")
        score -= 0.2

    if any(k in q_lower for k in ["amzn", "amazon"]) and "AMZN" not in tickers:
        issues.append("AMZN mention in question but not in ticker_filter")
        score -= 0.2

    score = max(0.0, score)
    return EvalResult(
        agent="conversation_agent",
        passed=len(issues) == 0,
        score=score,
        issues=issues,
        metadata={"route": route, "tickers": tickers},
    )


def eval_retriever_agent(state: dict) -> EvalResult:
    """Check retrieval quality: sufficient chunks, ticker match, non-empty content."""
    issues = []
    score = 1.0
    # Tracked independently so we can hard-fail on critical issues
    critical = False

    chunks = state.get("retrieved_chunks", [])
    ticker_filter = state.get("ticker_filter", [])

    if not chunks:
        issues.append("No chunks retrieved")
        return EvalResult("retriever_agent", False, 0.0, issues)

    if len(chunks) < 3:
        issues.append(f"Only {len(chunks)} chunks retrieved (expected ≥3)")
        score -= 0.5   # critical — not enough context
        critical = True

    # Check ticker alignment
    if ticker_filter:
        chunk_tickers = {c.get("ticker") for c in chunks}
        for t in ticker_filter:
            if t not in chunk_tickers:
                issues.append(f"No chunks for requested ticker {t}")
                score -= 0.5
                critical = True

    # Check for empty content (majority of chunks short = critical)
    empty = [i for i, c in enumerate(chunks) if len(c.get("content", "")) < 50]
    empty_ratio = len(empty) / len(chunks)
    if empty_ratio > 0.5:
        issues.append(f"Chunks {empty} have very short content")
        score -= 0.4
        critical = True
    elif empty:
        issues.append(f"Chunks {empty} have very short content")
        score -= 0.2

    # Check section diversity
    sections = {c.get("section") for c in chunks}
    if len(sections) < 2:
        issues.append(f"Low section diversity: only {sections}")
        score -= 0.1

    score = max(0.0, score)
    passed = (not critical) and score >= 0.7
    return EvalResult(
        agent="retriever_agent",
        passed=passed,
        score=score,
        issues=issues,
        metadata={
            "chunk_count": len(chunks),
            "sections": list(sections),
            "tickers_in_chunks": list({c.get("ticker") for c in chunks}),
        },
    )


def eval_market_data_agent(state: dict) -> EvalResult:
    """Check market data completeness: price, market cap, beta present."""
    issues = []
    score = 1.0

    market_data = state.get("market_data") or {}
    ticker_filter = state.get("ticker_filter") or list(market_data.keys())

    if not market_data:
        issues.append("No market data returned")
        return EvalResult("market_data_agent", False, 0.0, issues)

    required_fields = ["price", "market_cap", "pct_change", "beta", "sector"]
    critical = False
    for ticker, data in market_data.items():
        if "error" in data:
            issues.append(f"{ticker}: fetch error — {data['error']}")
            score -= 0.5
            critical = True
            continue
        missing = [f for f in required_fields if data.get(f) in (None, "N/A")]
        if len(missing) >= 2:
            issues.append(f"{ticker}: missing fields {missing}")
            score -= 0.15 * len(missing)
            critical = True
        elif missing:
            issues.append(f"{ticker}: missing fields {missing}")
            score -= 0.1 * len(missing)

    score = max(0.0, score)
    passed = (not critical) and score >= 0.7
    return EvalResult(
        agent="market_data_agent",
        passed=passed,
        score=score,
        issues=issues,
        metadata={t: {k: v for k, v in d.items() if k != "error"}
                  for t, d in market_data.items()},
    )


def eval_analyst_agent(state: dict) -> EvalResult:
    """Check analyst output: structured report present, key fields populated, no hallucination signals."""
    issues = []
    score = 1.0

    final_answer = state.get("final_answer", "")
    report = state.get("analyst_report") or {}

    if not final_answer or len(final_answer) < 100:
        issues.append("Final answer is too short or empty")
        return EvalResult("analyst_agent", False, 0.0, issues)

    critical = False

    if report.get("error"):
        issues.append(f"JSON parse error: {report['error']}")
        score -= 0.35
        critical = True

    # Check structured fields
    if not report.get("ticker") or report.get("ticker") == "?":
        issues.append("Missing or unknown ticker in report")
        score -= 0.2

    if not report.get("summary"):
        issues.append("Missing summary")
        score -= 0.1

    fin = report.get("financials") or {}
    populated = [k for k, v in fin.items() if v is not None]
    # For risk/segment/strategy questions, sparse financials are acceptable
    question = state.get("question", "").lower()
    is_non_financial_q = any(k in question for k in ["risk", "segment", "strategy", "overview", "business", "describe"])
    if len(populated) < 2 and not is_non_financial_q:
        issues.append(f"Only {len(populated)} financial fields populated")
        score -= 0.25
        critical = True
    elif len(populated) < 1:
        issues.append(f"No financial fields populated at all")
        score -= 0.15

    # Check answer references source data (has page citations or dollar amounts)
    import re
    has_numbers = bool(re.search(r"\$[\d,]+|\d+%|Page \d+", final_answer))
    if not has_numbers:
        issues.append("Answer contains no figures or page citations")
        score -= 0.25
        critical = True

    # Check for hallucination signal: answer contradicts retrieved context ticker
    ticker_filter = state.get("ticker_filter", [])
    if ticker_filter and report.get("ticker") not in (ticker_filter + ["BOTH", "?"]):
        issues.append(f"Report ticker '{report.get('ticker')}' doesn't match filter {ticker_filter}")
        score -= 0.4
        critical = True

    score = max(0.0, score)
    passed = (not critical) and score >= 0.7
    return EvalResult(
        agent="analyst_agent",
        passed=passed,
        score=score,
        issues=issues,
        metadata={
            "financials_populated": populated,
            "answer_length": len(final_answer),
            "report_ticker": report.get("ticker"),
        },
    )


def run_all_evals(state: dict, run_id: str | None = None) -> list[EvalResult]:
    """Run all evaluators against the final graph state and log to LangSmith."""
    results = [
        eval_conversation_agent(state),
        eval_retriever_agent(state),
        eval_market_data_agent(state),
        eval_analyst_agent(state),
    ]
    for r in results:
        log_feedback(run_id, r)
    return results
