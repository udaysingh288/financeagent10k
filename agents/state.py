from typing import Optional, Annotated
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


# ── Pydantic output schema ────────────────────────────────────────────────────

class FinancialMetrics(BaseModel):
    revenue: Optional[str] = Field(None, description="Total revenue / net operating revenues")
    net_income: Optional[str] = Field(None, description="Net income attributable to company")
    operating_income: Optional[str] = Field(None, description="Operating income")
    gross_profit: Optional[str] = Field(None, description="Gross profit")
    eps_diluted: Optional[str] = Field(None, description="Diluted EPS")
    fiscal_year: Optional[str] = Field(None, description="Fiscal year end date")


class AnalystReport(BaseModel):
    ticker: str = Field(..., description="Stock ticker symbol")
    company_name: str = Field(..., description="Full company name")
    summary: str = Field(..., description="2-3 sentence executive summary")
    financials: FinancialMetrics = Field(default_factory=FinancialMetrics)
    yoy_highlights: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    segments: list[str] = Field(default_factory=list)
    narrative: str = Field(..., description="Full narrative answer")


# ── LangGraph shared state ────────────────────────────────────────────────────

class GraphState(TypedDict):
    # conversation memory — add_messages merges lists automatically
    messages: Annotated[list[BaseMessage], add_messages]

    # current turn
    question: str
    ticker_filter: list[str]          # e.g. ["KO"], ["AMZN"], ["KO","AMZN"]
    needs_retrieval: bool

    # retriever agent output
    retrieved_chunks: list[dict]      # [{content, ticker, section, page}]
    formatted_context: str

    # analyst agent output
    analyst_report: Optional[dict]    # serialised AnalystReport
    final_answer: str

    # market data agent output
    market_data: Optional[dict]       # {ticker: {price, pct_change, market_cap, ...}}

    # per-agent eval results (set by each node, read by UI)
    eval_conversation: Optional[dict]
    eval_retriever: Optional[dict]
    eval_market_data: Optional[dict]
    eval_analyst: Optional[dict]

    # routing
    route: str                        # "retrieve" | "answer_from_memory" | "clarify"
