"""
Market Data Agent — fetches live stock data via yfinance for detected tickers.
Runs after retriever, before analyst.
"""
import yfinance as yf
from langsmith import traceable
from .state import GraphState
from .evaluators import eval_market_data_agent

# Map internal ticker labels to yfinance symbols (in case they differ)
TICKER_MAP = {
    "KO": "KO",
    "AMZN": "AMZN",
}


def _fetch(symbol: str) -> dict:
    try:
        info = yf.Ticker(symbol).info
        hist = yf.Ticker(symbol).history(period="2d")

        price = info.get("currentPrice") or info.get("regularMarketPrice")
        prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
        pct_change = ((price - prev_close) / prev_close * 100) if price and prev_close else None

        return {
            "ticker": symbol,
            "price": f"${price:.2f}" if price else "N/A",
            "pct_change": f"{pct_change:+.2f}%" if pct_change is not None else "N/A",
            "market_cap": _fmt_large(info.get("marketCap")),
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "beta": f"{info.get('beta', 'N/A'):.2f}" if isinstance(info.get("beta"), float) else "N/A",
            "pe_ratio": f"{info.get('trailingPE', 'N/A'):.1f}" if isinstance(info.get("trailingPE"), float) else "N/A",
            "52w_high": f"${info.get('fiftyTwoWeekHigh', 'N/A'):.2f}" if isinstance(info.get("fiftyTwoWeekHigh"), float) else "N/A",
            "52w_low": f"${info.get('fiftyTwoWeekLow', 'N/A'):.2f}" if isinstance(info.get("fiftyTwoWeekLow"), float) else "N/A",
        }
    except Exception as e:
        return {"ticker": symbol, "error": str(e)}


def _fmt_large(val) -> str:
    if val is None:
        return "N/A"
    if val >= 1e12:
        return f"${val/1e12:.2f}T"
    if val >= 1e9:
        return f"${val/1e9:.2f}B"
    if val >= 1e6:
        return f"${val/1e6:.2f}M"
    return f"${val:,.0f}"


@traceable(name="market_data_agent", tags=["market_data"])
def market_data_agent(state: GraphState) -> dict:
    tickers = state.get("ticker_filter") or []

    # If no specific ticker detected, fetch both
    if not tickers:
        tickers = list(TICKER_MAP.keys())

    market_data = {}
    for label in tickers:
        symbol = TICKER_MAP.get(label, label)
        market_data[label] = _fetch(symbol)

    output = {"market_data": market_data}
    eval_result = eval_market_data_agent({**state, **output})
    return {**output, "eval_market_data": eval_result.to_dict()}
