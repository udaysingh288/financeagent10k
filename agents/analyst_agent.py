"""
Analyst Agent — reads retrieved context + conversation history,
extracts financial metrics into an AnalystReport, returns formatted markdown.
"""
import os
import json
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage
from langsmith import traceable
from .state import GraphState, AnalystReport, FinancialMetrics
from .evaluators import eval_analyst_agent

_llm = None

def _get_llm():
    global _llm
    if _llm is None:
        _llm = ChatAnthropic(
            model="claude-haiku-4-5-20251001",
            temperature=0.1,
            api_key=os.getenv("ANTHROPIC_API_KEY")
        )
    return _llm

_SYSTEM = """You are an expert financial analyst specialising in SEC 10-K filings.

You will receive:
1. Retrieved document chunks labelled [TICKER | section | Page N]
2. Prior conversation history
3. The user's current question

Your job is to answer the question and return a JSON object that matches this schema:
{
  "ticker": "KO or AMZN or BOTH",
  "company_name": "...",
  "summary": "2-3 sentence executive summary",
  "financials": {
    "revenue": "...",
    "net_income": "...",
    "operating_income": "...",
    "gross_profit": "...",
    "eps_diluted": "...",
    "fiscal_year": "..."
  },
  "yoy_highlights": ["...", "..."],
  "key_risks": ["...", "..."],
  "segments": ["...", "..."],
  "narrative": "Full detailed answer to the user question"
}

RULES:
- Pull exact figures from the chunks. Never fabricate numbers.
- If a field is unavailable in the context, set it to null.
- For "narrative", write a full structured markdown answer using these headers:
  **[TICKER] Summary**, **Key Financial Figures**, **YoY Highlights**, **Key Risks**, **Segments**
- Always cite page numbers when quoting figures.
- Return ONLY the JSON object. No markdown fences.
"""


def _history_to_text(messages: list[BaseMessage]) -> str:
    if not messages:
        return "None"
    recent = messages[-6:]
    return "\n".join(f"{m.type.upper()}: {m.content[:300]}" for m in recent)


@traceable(name="analyst_agent", tags=["analysis", "llm"])
def analyst_agent(state: GraphState) -> dict:
    question = state["question"]
    context = state.get("formatted_context", "")
    history = _history_to_text(state.get("messages", []))
    market_data = state.get("market_data") or {}

    user_content = f"""Prior conversation:
{history}

Retrieved context:
{context}

User question: {question}"""

    response = _get_llm().invoke([
        SystemMessage(content=_SYSTEM),
        HumanMessage(content=user_content)
    ])

    # Strip markdown fences the model sometimes adds
    raw = response.content.strip()
    for fence in ("```json", "```"):
        raw = raw.strip(fence)
    raw = raw.strip()

    try:
        data = json.loads(raw)

        # Safely build FinancialMetrics — ignore unknown keys, skip nulls
        fin_raw = data.get("financials") or {}
        fin_fields = FinancialMetrics.model_fields.keys()
        fin_clean = {k: str(v) for k, v in fin_raw.items() if k in fin_fields and v is not None}
        financials = FinancialMetrics(**fin_clean)

        report = AnalystReport(
            ticker=data.get("ticker") or "?",
            company_name=data.get("company_name") or "",
            summary=data.get("summary") or "",
            financials=financials,
            yoy_highlights=data.get("yoy_highlights") or [],
            key_risks=data.get("key_risks") or [],
            segments=data.get("segments") or [],
            # LLM sometimes uses "detailed_answer" instead of "narrative"
            narrative=data.get("narrative") or data.get("detailed_answer") or data.get("answer") or raw,
        )
        final_answer = _format_report(report, market_data)
        analyst_report_dict = report.model_dump()
    except Exception as exc:
        final_answer = _market_data_block(market_data) + "\n\n" + raw
        analyst_report_dict = {"narrative": raw, "ticker": "?", "company_name": "", "error": str(exc)}

    output = {
        "analyst_report": analyst_report_dict,
        "final_answer": final_answer,
    }
    eval_result = eval_analyst_agent({**state, **output})
    return {**output, "eval_analyst": eval_result.to_dict()}


def _market_data_block(market_data: dict) -> str:
    if not market_data:
        return ""
    lines = ["#### 📈 Live Market Data"]
    lines.append("| Ticker | Price | Change | Market Cap | Sector | Beta | P/E | 52W High | 52W Low |")
    lines.append("|--------|-------|--------|------------|--------|------|-----|----------|---------|")
    for ticker, d in market_data.items():
        if "error" in d:
            lines.append(f"| {ticker} | — | — | — | — | — | — | — | — |")
        else:
            change = d.get("pct_change", "N/A")
            arrow = "🔺" if change.startswith("+") else ("🔻" if change.startswith("-") else "")
            lines.append(
                f"| **{ticker}** | {d.get('price','N/A')} | {arrow} {change} | "
                f"{d.get('market_cap','N/A')} | {d.get('sector','N/A')} | "
                f"{d.get('beta','N/A')} | {d.get('pe_ratio','N/A')} | "
                f"{d.get('52w_high','N/A')} | {d.get('52w_low','N/A')} |"
            )
    return "\n".join(lines)


def _format_report(report: AnalystReport, market_data: dict = None) -> str:
    f = report.financials
    lines = [f"### {report.ticker} — {report.company_name}", ""]
    lines.append(f"**Summary:** {report.summary}")
    lines.append("")

    # Live market data block first
    if market_data:
        lines.append(_market_data_block(market_data))
        lines.append("")

    # SEC filing financials table
    rows = [
        ("Revenue (10-K)", f.revenue),
        ("Net Income (10-K)", f.net_income),
        ("Operating Income (10-K)", f.operating_income),
        ("Gross Profit (10-K)", f.gross_profit),
        ("Diluted EPS (10-K)", f.eps_diluted),
        ("Fiscal Year End", f.fiscal_year),
    ]
    lines.append("#### 📄 SEC Filing Financials")
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    for label, val in rows:
        if val:
            lines.append(f"| {label} | {val} |")
    lines.append("")

    if report.yoy_highlights:
        lines.append("**YoY Highlights**")
        for h in report.yoy_highlights:
            lines.append(f"- {h}")
        lines.append("")

    if report.key_risks:
        lines.append("**Key Risks**")
        for r in report.key_risks:
            lines.append(f"- {r}")
        lines.append("")

    if report.segments:
        lines.append("**Segments / Geographies**")
        for s in report.segments:
            lines.append(f"- {s}")
        lines.append("")

    lines.append("---")
    lines.append("**Detailed Answer**")
    lines.append(report.narrative)

    return "\n".join(lines)
