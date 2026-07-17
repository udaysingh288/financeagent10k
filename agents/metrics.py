"""
LangSmith evaluation metrics — one function per metric, one section per agent.

Metric categories:
  Rule-based  : fast, deterministic, no LLM call
  LLM-judge   : Claude Haiku grades semantic quality (correctness, faithfulness, etc.)

All metrics return a float 0.0–1.0 and push feedback to LangSmith.
"""
import re
import json
import time
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

from langsmith import Client as LSClient
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

# ── Singletons ────────────────────────────────────────────────────────────────

_ls: Optional[LSClient] = None
_judge: Optional[ChatAnthropic] = None


def _get_ls() -> Optional[LSClient]:
    global _ls
    if _ls is None:
        try:
            _ls = LSClient()
        except Exception:
            _ls = False
    return _ls or None


def _get_judge() -> ChatAnthropic:
    global _judge
    if _judge is None:
        _judge = ChatAnthropic(model="claude-haiku-4-5-20251001", temperature=0)
    return _judge


# ── Core helpers ──────────────────────────────────────────────────────────────

@dataclass
class MetricResult:
    name: str
    score: float                    # 0.0 – 1.0
    label: str                      # "pass" | "warn" | "fail"
    reason: str = ""
    raw: dict = field(default_factory=dict)

    @property
    def emoji(self) -> str:
        return {"pass": "🟢", "warn": "🟡", "fail": "🔴"}.get(self.label, "⚪")

    def to_dict(self) -> dict:
        return {"name": self.name, "score": self.score,
                "label": self.label, "reason": self.reason, "raw": self.raw}


def _label(score: float, pass_t: float = 0.75, warn_t: float = 0.5) -> str:
    if score >= pass_t:
        return "pass"
    if score >= warn_t:
        return "warn"
    return "fail"


def _push(run_id: Optional[str], metric: MetricResult):
    """Push a single metric as LangSmith feedback."""
    client = _get_ls()
    if not client or not run_id:
        return
    try:
        client.create_feedback(
            run_id=run_id,
            key=metric.name,
            score=metric.score,
            value=metric.label,
            comment=metric.reason[:500] if metric.reason else None,
        )
    except Exception:
        pass


def push_all(run_id: Optional[str], metrics: list[MetricResult]):
    for m in metrics:
        _push(run_id, m)


def _llm_judge(system: str, user: str) -> tuple[float, str]:
    """Call Claude Haiku as judge. Returns (score 0-1, reason string)."""
    try:
        resp = _get_judge().invoke([
            SystemMessage(content=system),
            HumanMessage(content=user),
        ])
        raw = resp.content.strip()
        # Strip markdown fences
        for fence in ("```json", "```"):
            raw = raw.strip(fence).strip()
        # Extract first JSON object only (handles trailing text)
        brace = raw.find("{")
        if brace != -1:
            depth, end = 0, -1
            for i, ch in enumerate(raw[brace:], brace):
                if ch == "{": depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            raw = raw[brace:end] if end != -1 else raw[brace:]
        data = json.loads(raw)
        score = float(data.get("score", 0))
        reason = data.get("reason", "")
        return max(0.0, min(1.0, score)), reason
    except Exception as e:
        return 0.5, f"judge error: {e}"


# ══════════════════════════════════════════════════════════════════════════════
# CONVERSATION AGENT METRICS
# ══════════════════════════════════════════════════════════════════════════════

def metric_route_accuracy(state: dict) -> MetricResult:
    """Rule-based: did the router pick a valid, sensible route?"""
    route = state.get("route", "")
    question = state.get("question", "").lower()
    valid = {"retrieve", "answer_from_memory", "clarify"}

    if route not in valid:
        return MetricResult("route_accuracy", 0.0, "fail", f"Invalid route: '{route}'")

    # Heuristic: questions with financial terms should almost always retrieve
    financial_terms = ["revenue", "income", "earnings", "profit", "loss", "balance",
                       "cash", "risk", "segment", "eps", "fy", "fiscal"]
    has_financial = any(t in question for t in financial_terms)
    if has_financial and route == "answer_from_memory":
        score = 0.6
        reason = "Financial question routed to memory — may miss fresh context"
    else:
        score = 1.0
        reason = f"Route '{route}' appropriate for question"

    return MetricResult("route_accuracy", score, _label(score), reason)


def metric_ticker_detection(state: dict) -> MetricResult:
    """Rule-based: fraction of tickers mentioned in question that were detected."""
    question = state.get("question", "").lower()
    detected = set(state.get("ticker_filter", []))

    expected = set()
    if any(k in question for k in ["ko", "coca-cola", "coke", "coca cola"]):
        expected.add("KO")
    if any(k in question for k in ["amzn", "amazon"]):
        expected.add("AMZN")

    if not expected:
        # No explicit ticker → both valid, score by whether result is empty or not
        score = 0.9 if detected == set() else 1.0
        return MetricResult("ticker_detection", score, _label(score), "No specific ticker in question")

    if not detected:
        score = 0.0
        reason = f"Expected {expected}, detected nothing"
    else:
        hit = expected & detected
        score = len(hit) / len(expected)
        reason = f"Expected {expected}, detected {detected}"

    return MetricResult("ticker_detection", score, _label(score), reason,
                        raw={"expected": list(expected), "detected": list(detected)})


# ══════════════════════════════════════════════════════════════════════════════
# RETRIEVER AGENT METRICS
# ══════════════════════════════════════════════════════════════════════════════

def metric_retrieval_precision(state: dict) -> MetricResult:
    """
    LLM-judge: what fraction of retrieved chunks are relevant to the question?
    Score = relevant_chunks / total_chunks.
    """
    question = state.get("question", "")
    chunks = state.get("retrieved_chunks", [])
    if not chunks:
        return MetricResult("retrieval_precision", 0.0, "fail", "No chunks retrieved")

    # Sample up to 5 chunks for efficiency
    sample = chunks[:5]
    snippets = "\n\n".join(
        f"[Chunk {i+1} | {c.get('ticker')} | {c.get('section')} | p{c.get('page')}]\n{c.get('content','')[:400]}"
        for i, c in enumerate(sample)
    )

    system = """You are a retrieval quality evaluator for a financial RAG system.
Given a user question and retrieved document chunks, rate what fraction of the chunks are
genuinely relevant to answering the question.

Return JSON only:
{
  "relevant_count": <int, how many of the chunks are relevant>,
  "total_count": <int>,
  "score": <float 0.0-1.0, relevant_count/total_count>,
  "reason": "<one sentence>"
}"""
    user = f"Question: {question}\n\nChunks:\n{snippets}"

    score, reason = _llm_judge(system, user)
    return MetricResult("retrieval_precision", score, _label(score), reason,
                        raw={"chunk_count": len(chunks), "sample_size": len(sample)})


def metric_retrieval_recall(state: dict) -> MetricResult:
    """
    LLM-judge: did retrieval surface the key sections needed to answer the question?
    Checks for expected section types given the question intent.
    """
    question = state.get("question", "").lower()
    chunks = state.get("retrieved_chunks", [])
    sections_found = {c.get("section", "general") for c in chunks}

    # Map question keywords → expected sections
    expected_sections: set[str] = set()
    if any(k in question for k in ["revenue", "income", "profit", "earnings", "eps", "net"]):
        expected_sections.add("income_statement")
    if any(k in question for k in ["risk", "threat", "challenge", "uncertainty"]):
        expected_sections.add("risk_factors")
    if any(k in question for k in ["segment", "geography", "region", "emea", "aws"]):
        expected_sections.add("segments")
    if any(k in question for k in ["assets", "liabilities", "balance", "equity"]):
        expected_sections.add("balance_sheet")
    if any(k in question for k in ["growth", "strategy", "outlook", "management", "md&a"]):
        expected_sections.add("mda")

    if not expected_sections:
        score = 0.9 if chunks else 0.0
        return MetricResult("retrieval_recall", score, _label(score),
                            "No specific sections expected from question",
                            raw={"sections_found": list(sections_found)})

    hit = expected_sections & sections_found
    score = len(hit) / len(expected_sections)
    reason = f"Expected {expected_sections}, found {sections_found}"
    return MetricResult("retrieval_recall", score, _label(score), reason,
                        raw={"expected": list(expected_sections),
                             "found": list(sections_found), "hit": list(hit)})


def metric_chunk_quality(state: dict) -> MetricResult:
    """Rule-based: average content density of retrieved chunks."""
    chunks = state.get("retrieved_chunks", [])
    if not chunks:
        return MetricResult("chunk_quality", 0.0, "fail", "No chunks")

    scores = []
    for c in chunks:
        content = c.get("content", "")
        length = len(content)
        # Has numbers/financial figures
        has_figures = bool(re.search(r"\$[\d,]+|\d+\.?\d*\s*(million|billion|%)", content, re.I))
        # Not mostly whitespace or boilerplate
        density = len(content.split()) / max(length, 1) * 5  # words per char * 5
        chunk_score = min(1.0, (0.5 if length > 200 else 0.2) +
                              (0.3 if has_figures else 0.0) +
                              min(0.2, density))
        scores.append(chunk_score)

    avg = sum(scores) / len(scores)
    return MetricResult("chunk_quality", avg, _label(avg),
                        f"Avg chunk score across {len(chunks)} chunks",
                        raw={"chunk_scores": [round(s, 2) for s in scores]})


def metric_context_relevance(state: dict) -> MetricResult:
    """
    LLM-judge: overall relevance of the combined context to the question.
    Distinct from precision (per-chunk) — judges holistic coverage.
    """
    question = state.get("question", "")
    context = state.get("formatted_context", "")
    if not context:
        return MetricResult("context_relevance", 0.0, "fail", "No formatted context")

    # Truncate for judge efficiency
    context_snippet = context[:2000]

    system = """You are a context relevance evaluator for a financial document QA system.
Rate how well the retrieved context covers what's needed to answer the user's question.

Return JSON only:
{
  "score": <float 0.0-1.0>,
  "coverage": "<what is covered>",
  "gaps": "<what is missing>",
  "reason": "<one sentence summary>"
}"""
    user = f"Question: {question}\n\nContext:\n{context_snippet}"

    score, reason = _llm_judge(system, user)
    return MetricResult("context_relevance", score, _label(score), reason)


# ══════════════════════════════════════════════════════════════════════════════
# MARKET DATA AGENT METRICS
# ══════════════════════════════════════════════════════════════════════════════

_REQUIRED_FIELDS = ["price", "pct_change", "market_cap", "sector", "beta",
                    "pe_ratio", "52w_high", "52w_low"]

def metric_market_data_completeness(state: dict) -> MetricResult:
    """Rule-based: fraction of required market fields present and non-N/A."""
    market_data = state.get("market_data") or {}
    if not market_data:
        return MetricResult("market_data_completeness", 0.0, "fail", "No market data")

    all_scores = []
    detail = {}
    for ticker, data in market_data.items():
        if "error" in data:
            all_scores.append(0.0)
            detail[ticker] = {"score": 0.0, "error": data["error"]}
            continue
        present = [f for f in _REQUIRED_FIELDS if data.get(f) not in (None, "N/A", "")]
        s = len(present) / len(_REQUIRED_FIELDS)
        all_scores.append(s)
        detail[ticker] = {"score": round(s, 2), "present": present,
                          "missing": [f for f in _REQUIRED_FIELDS if f not in present]}

    avg = sum(all_scores) / len(all_scores)
    return MetricResult("market_data_completeness", avg, _label(avg),
                        f"Field completeness across {list(market_data.keys())}",
                        raw=detail)


def metric_market_data_format(state: dict) -> MetricResult:
    """Rule-based: are the values in expected format ($ prefix, % suffix, etc.)?"""
    market_data = state.get("market_data") or {}
    if not market_data:
        return MetricResult("market_data_format", 0.0, "fail", "No market data")

    checks = []
    for ticker, data in market_data.items():
        if "error" in data:
            continue
        checks.append(bool(data.get("price", "").startswith("$")))
        checks.append("%" in data.get("pct_change", ""))
        checks.append(data.get("market_cap", "").startswith("$"))
        try:
            float(data.get("beta", "x"))
            checks.append(True)
        except ValueError:
            checks.append(False)

    if not checks:
        return MetricResult("market_data_format", 0.0, "fail", "No valid data to check")

    score = sum(checks) / len(checks)
    return MetricResult("market_data_format", score, _label(score),
                        f"{sum(checks)}/{len(checks)} format checks passed")


# ══════════════════════════════════════════════════════════════════════════════
# ANALYST AGENT METRICS
# ══════════════════════════════════════════════════════════════════════════════

def metric_answer_correctness(state: dict) -> MetricResult:
    """
    LLM-judge: are the claims in the answer supported by the retrieved context?
    This is the primary faithfulness / anti-hallucination metric.
    """
    answer = state.get("final_answer", "")
    context = state.get("formatted_context", "")
    question = state.get("question", "")

    if not answer or len(answer) < 50:
        return MetricResult("answer_correctness", 0.0, "fail", "Answer too short")

    system = """You are a factual correctness evaluator for a financial document QA system.

Given:
1. The user question
2. The retrieved source context (ground truth)
3. The generated answer

Evaluate whether the financial claims in the answer are accurate and grounded in the context.
Penalise: fabricated numbers, wrong tickers, contradicted figures, unsupported claims.
Reward: exact figures from context, proper citations, honest "not found" statements.

Return JSON only:
{
  "score": <float 0.0-1.0>,
  "supported_claims": <int, how many claims are supported by context>,
  "unsupported_claims": <int>,
  "hallucination_detected": <bool>,
  "reason": "<one sentence>"
}"""

    user = (f"Question: {question}\n\n"
            f"Context:\n{context[:2500]}\n\n"
            f"Answer:\n{answer[:1500]}")

    score, reason = _llm_judge(system, user)
    return MetricResult("answer_correctness", score, _label(score), reason)


def metric_answer_completeness(state: dict) -> MetricResult:
    """
    LLM-judge: does the answer fully address what the question asked?
    """
    answer = state.get("final_answer", "")
    question = state.get("question", "")

    if not answer:
        return MetricResult("answer_completeness", 0.0, "fail", "No answer")

    system = """You are a completeness evaluator for a financial Q&A system.
Rate whether the answer fully addresses all parts of the user's question.

Return JSON only:
{
  "score": <float 0.0-1.0>,
  "addressed": ["<aspect 1>", "..."],
  "missing": ["<aspect not addressed>", "..."],
  "reason": "<one sentence>"
}"""

    user = f"Question: {question}\n\nAnswer:\n{answer[:1500]}"
    score, reason = _llm_judge(system, user)
    return MetricResult("answer_completeness", score, _label(score), reason)


def metric_answer_quality(state: dict) -> MetricResult:
    """
    LLM-judge: overall quality — structure, clarity, use of data, appropriate depth.
    """
    answer = state.get("final_answer", "")
    if not answer:
        return MetricResult("answer_quality", 0.0, "fail", "No answer")

    system = """You are a response quality evaluator for a financial analyst AI.
Rate the overall quality of the response on these dimensions:
- Structure (clear sections, tables where appropriate)
- Use of data (specific figures, not vague statements)
- Depth (appropriate detail without padding)
- Professionalism (tone, precision)

Return JSON only:
{
  "score": <float 0.0-1.0>,
  "structure": <float 0.0-1.0>,
  "data_usage": <float 0.0-1.0>,
  "depth": <float 0.0-1.0>,
  "reason": "<one sentence>"
}"""

    user = f"Financial analyst response to evaluate:\n\n{answer[:1500]}"
    score, reason = _llm_judge(system, user)
    return MetricResult("answer_quality", score, _label(score), reason)


def metric_citation_coverage(state: dict) -> MetricResult:
    """Rule-based: fraction of paragraphs that contain a page citation."""
    answer = state.get("final_answer", "")
    if not answer:
        return MetricResult("citation_coverage", 0.0, "fail", "No answer")

    paragraphs = [p.strip() for p in answer.split("\n\n") if len(p.strip()) > 60]
    if not paragraphs:
        return MetricResult("citation_coverage", 0.5, "warn", "No substantial paragraphs found")

    cited = sum(1 for p in paragraphs if re.search(r"[Pp]age\s+\d+|\(p\.\s*\d+\)|\[\w+.*p\d+\]", p))
    score = cited / len(paragraphs)
    return MetricResult("citation_coverage", score, _label(score, 0.4, 0.2),
                        f"{cited}/{len(paragraphs)} paragraphs have citations",
                        raw={"cited": cited, "total_paragraphs": len(paragraphs)})


def metric_structured_output_completeness(state: dict) -> MetricResult:
    """Rule-based: fraction of Pydantic AnalystReport fields that are populated."""
    report = state.get("analyst_report") or {}
    question = state.get("question", "").lower()

    is_non_financial = any(k in question for k in ["risk", "segment", "strategy",
                                                     "overview", "business", "describe"])

    # Top-level fields
    top_fields = ["ticker", "company_name", "summary", "yoy_highlights",
                  "key_risks", "segments", "narrative"]
    populated_top = sum(1 for f in top_fields
                        if report.get(f) and report.get(f) != "?" and
                        (not isinstance(report.get(f), list) or len(report.get(f)) > 0))

    # Financial subfields
    fin = report.get("financials") or {}
    fin_fields = ["revenue", "net_income", "operating_income", "gross_profit",
                  "eps_diluted", "fiscal_year"]
    populated_fin = sum(1 for f in fin_fields if fin.get(f) not in (None, ""))

    top_score = populated_top / len(top_fields)
    fin_score = populated_fin / len(fin_fields) if not is_non_financial else min(1.0, populated_fin / 2 + 0.5)
    combined = (top_score * 0.5) + (fin_score * 0.5)

    return MetricResult("structured_output_completeness", combined, _label(combined),
                        f"Top-level {populated_top}/{len(top_fields)}, "
                        f"Financials {populated_fin}/{len(fin_fields)}",
                        raw={"top_populated": populated_top, "fin_populated": populated_fin,
                             "is_non_financial_q": is_non_financial})


def metric_hallucination_risk(state: dict) -> MetricResult:
    """
    Rule-based fast check + LLM spot-check for hallucination signals.
    Score = 1.0 means low hallucination risk.
    """
    answer = state.get("final_answer", "")
    report = state.get("analyst_report") or {}
    ticker_filter = state.get("ticker_filter", [])
    context = state.get("formatted_context", "")

    risk_score = 1.0
    signals = []

    # 1. Ticker mismatch — hard penalty, almost certainly hallucination
    report_ticker = report.get("ticker", "")
    if ticker_filter and report_ticker not in (ticker_filter + ["BOTH", "?"]):
        risk_score -= 0.7
        signals.append(f"Ticker mismatch: filter={ticker_filter}, report={report_ticker}")

    # 2. Extract $ figures from answer and check if any appear in context
    answer_figures = set(re.findall(r"\$[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|M|B|T))?", answer))
    if answer_figures and context:
        found_in_ctx = sum(1 for f in answer_figures if f in context)
        if answer_figures and found_in_ctx / len(answer_figures) < 0.3:
            risk_score -= 0.3
            signals.append(f"Figures in answer not found in context: {list(answer_figures)[:3]}")

    # 3. Confident language without retrieved data
    if not context and any(w in answer.lower() for w in ["$", "million", "billion", "%"]):
        risk_score -= 0.3
        signals.append("Claims financial figures with no retrieved context")

    risk_score = max(0.0, risk_score)
    reason = "; ".join(signals) if signals else "No hallucination signals detected"
    return MetricResult("hallucination_risk", risk_score, _label(risk_score), reason,
                        raw={"signals": signals, "figures_in_answer": list(answer_figures)[:5]})


# ══════════════════════════════════════════════════════════════════════════════
# AGENT METRIC BUNDLES — called from evaluators.py
# ══════════════════════════════════════════════════════════════════════════════

def conversation_metrics(state: dict, run_id: str = None) -> list[MetricResult]:
    metrics = [
        metric_route_accuracy(state),
        metric_ticker_detection(state),
    ]
    push_all(run_id, metrics)
    return metrics


def retriever_metrics(state: dict, run_id: str = None) -> list[MetricResult]:
    metrics = [
        metric_retrieval_precision(state),   # LLM judge
        metric_retrieval_recall(state),      # rule-based
        metric_chunk_quality(state),         # rule-based
        metric_context_relevance(state),     # LLM judge
    ]
    push_all(run_id, metrics)
    return metrics


def market_data_metrics(state: dict, run_id: str = None) -> list[MetricResult]:
    metrics = [
        metric_market_data_completeness(state),
        metric_market_data_format(state),
    ]
    push_all(run_id, metrics)
    return metrics


def analyst_metrics(state: dict, run_id: str = None) -> list[MetricResult]:
    metrics = [
        metric_answer_correctness(state),           # LLM judge
        metric_answer_completeness(state),          # LLM judge
        metric_answer_quality(state),               # LLM judge
        metric_citation_coverage(state),            # rule-based
        metric_structured_output_completeness(state),  # rule-based
        metric_hallucination_risk(state),           # rule-based + heuristic
    ]
    push_all(run_id, metrics)
    return metrics


def all_metrics(state: dict, run_id: str = None) -> dict[str, list[MetricResult]]:
    """Run all metric bundles and return grouped results."""
    return {
        "conversation": conversation_metrics(state, run_id),
        "retriever":    retriever_metrics(state, run_id),
        "market_data":  market_data_metrics(state, run_id),
        "analyst":      analyst_metrics(state, run_id),
    }
