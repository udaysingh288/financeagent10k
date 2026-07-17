"""
Creates a single-slide pitch deck for the 10-K Multi-Agent RAG Analyzer.
Audience: client stakeholders / interview panel.
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import copy

# ── Brand colours ─────────────────────────────────────────────────────────────
NAVY        = RGBColor(0x0D, 0x1B, 0x3E)   # deep navy — primary background
TEAL        = RGBColor(0x00, 0xB4, 0xD8)   # accent / highlights
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GREY  = RGBColor(0xF0, 0xF4, 0xF8)
MID_GREY    = RGBColor(0x8D, 0x99, 0xAE)
GREEN       = RGBColor(0x2D, 0xC6, 0x71)
AMBER       = RGBColor(0xF5, 0xA6, 0x23)
CARD_BG     = RGBColor(0x14, 0x2A, 0x5A)   # slightly lighter navy for cards

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)


def rgb(r, g, b):
    return RGBColor(r, g, b)


def add_rect(slide, left, top, width, height, fill_color, alpha=None):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    return shape


def add_text(slide, text, left, top, width, height,
             font_size=12, bold=False, color=WHITE,
             align=PP_ALIGN.LEFT, italic=False, wrap=True):
    txBox = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = txBox.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return txBox


def add_multiline(slide, lines, left, top, width, height,
                  font_size=10, color=WHITE, bold=False,
                  line_color=None, bullet=None):
    txBox = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = txBox.text_frame
    tf.word_wrap = True
    first = True
    for line in lines:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.space_before = Pt(2)
        run = p.add_run()
        run.text = (bullet + " " + line) if bullet else line
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.color.rgb = line_color or color
    return txBox


def create_slide():
    prs = Presentation()
    prs.slide_width  = SLIDE_W
    prs.slide_height = SLIDE_H

    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    # ── Full background ────────────────────────────────────────────────────────
    bg = add_rect(slide, 0, 0, 13.33, 7.5, NAVY)

    # ── Top accent bar ─────────────────────────────────────────────────────────
    add_rect(slide, 0, 0, 13.33, 0.07, TEAL)

    # ── Left header band ──────────────────────────────────────────────────────
    add_rect(slide, 0, 0.07, 4.2, 7.43, CARD_BG)

    # ── Header text (left panel) ───────────────────────────────────────────────
    add_text(slide, "10-K INTELLIGENCE PLATFORM",
             0.2, 0.15, 3.8, 0.45,
             font_size=11, bold=True, color=TEAL, align=PP_ALIGN.LEFT)

    add_text(slide, "AI-Powered SEC Filing Analyzer\nfor Institutional Investors",
             0.2, 0.55, 3.8, 0.85,
             font_size=18, bold=True, color=WHITE, align=PP_ALIGN.LEFT)

    add_text(slide, "Multi-Agent RAG · LangGraph · LangSmith",
             0.2, 1.38, 3.8, 0.3,
             font_size=9, bold=False, color=TEAL, align=PP_ALIGN.LEFT, italic=True)

    # Divider
    add_rect(slide, 0.2, 1.72, 3.6, 0.03, TEAL)

    # Problem statement
    add_text(slide, "THE PROBLEM",
             0.2, 1.82, 3.6, 0.28, font_size=8, bold=True, color=MID_GREY)

    add_multiline(slide, [
        "Analysts spend 60–80% of time manually reading 200+ page 10-K filings",
        "Critical data buried across risk, financials & MD&A sections",
        "No unified view linking live market data to filing insights",
    ], 0.2, 2.1, 3.75, 1.1, font_size=9.5, color=WHITE, bullet="▸")

    # Divider
    add_rect(slide, 0.2, 3.2, 3.6, 0.03, TEAL)

    # Metrics panel
    add_text(slide, "PILOT RESULTS — KO & AMZN 10-K",
             0.2, 3.28, 3.6, 0.28, font_size=8, bold=True, color=MID_GREY)

    metrics = [
        ("875",   "Document Chunks Indexed"),
        ("~12s",  "End-to-end Response Time"),
        ("14",    "Eval Metrics per Query"),
        ("4",     "Autonomous Agents"),
        ("100%",  "Eval Test Pass Rate"),
    ]
    for i, (val, label) in enumerate(metrics):
        row_y = 3.6 + i * 0.62
        add_text(slide, val, 0.2, row_y, 1.1, 0.5,
                 font_size=22, bold=True, color=GREEN)
        add_text(slide, label, 1.35, row_y + 0.08, 2.7, 0.4,
                 font_size=8.5, color=MID_GREY)

    # ── Right panel — 3 columns ────────────────────────────────────────────────
    # Column headers
    cols = [
        {
            "x": 4.45, "title": "🔀  HOW IT WORKS",
            "title_color": TEAL,
            "items": [
                ("Conversation Agent",  "Routes query, detects ticker (KO / AMZN)"),
                ("Retriever Agent",     "Semantic search over 875 indexed chunks via ChromaDB"),
                ("Market Data Agent",   "Fetches live price, market cap, beta via yfinance"),
                ("Analyst Agent",       "Claude Haiku generates structured Pydantic report"),
                ("LangGraph Edges",     "Conditional routing — memory skip if context is fresh"),
                ("Session Memory",      "InMemoryChatHistory preserves multi-turn context"),
            ],
            "width": 2.9,
        },
        {
            "x": 7.55, "title": "📊  OUTPUT FORMAT",
            "title_color": TEAL,
            "items": [
                ("Live Market Data",    "Price · Change · Cap · Sector · Beta · P/E · 52W range"),
                ("SEC Filing Numbers",  "Revenue · Net Income · Op. Income · Gross Profit · EPS"),
                ("YoY Highlights",      "Year-over-year comparison pulled from 10-K narrative"),
                ("Key Risk Factors",    "Structured bullet extraction from risk_factors section"),
                ("Segment Breakdown",   "Geography / business unit revenue attribution"),
                ("Page Citations",      "Every claim linked to source page for audit trail"),
            ],
            "width": 2.9,
        },
        {
            "x": 10.65, "title": "🧪  EVAL & OBSERVABILITY",
            "title_color": TEAL,
            "items": [
                ("Route Accuracy",       "Valid route + correct ticker detected"),
                ("Retrieval Precision",  "LLM-judge: % chunks relevant to question"),
                ("Retrieval Recall",     "Expected sections (income / risk / segments) found"),
                ("Answer Correctness",   "LLM-judge: claims grounded in retrieved context"),
                ("Hallucination Risk",   "Ticker mismatch + figure-in-context checks"),
                ("LangSmith Tracing",   "All 14 metrics pushed per query for dashboarding"),
            ],
            "width": 2.5,
        },
    ]

    for col in cols:
        x = col["x"]
        w = col["width"]

        # Column card background
        add_rect(slide, x - 0.08, 0.12, w + 0.16, 6.75, CARD_BG)

        # Column title
        add_text(slide, col["title"],
                 x, 0.2, w, 0.35,
                 font_size=9.5, bold=True, color=col["title_color"], align=PP_ALIGN.LEFT)

        # Divider
        add_rect(slide, x, 0.56, w, 0.025, TEAL)

        # Items
        for j, (heading, detail) in enumerate(col["items"]):
            item_y = 0.65 + j * 0.99
            # Small teal bullet
            add_rect(slide, x, item_y + 0.06, 0.06, 0.06, TEAL)
            # Heading
            add_text(slide, heading,
                     x + 0.12, item_y, w - 0.12, 0.28,
                     font_size=9, bold=True, color=WHITE)
            # Detail
            add_text(slide, detail,
                     x + 0.12, item_y + 0.28, w - 0.12, 0.62,
                     font_size=8, color=MID_GREY, wrap=True)

    # ── Bottom bar ─────────────────────────────────────────────────────────────
    add_rect(slide, 0, 7.08, 13.33, 0.42, RGBColor(0x08, 0x11, 0x28))
    add_text(slide,
             "Tech Stack:  Python · LangGraph · LangChain · Claude Haiku (Anthropic) · ChromaDB · HuggingFace Embeddings · yfinance · LangSmith · Streamlit · Pydantic",
             0.2, 7.1, 10.5, 0.38, font_size=7.5, color=MID_GREY, align=PP_ALIGN.LEFT)

    add_text(slide, "CONFIDENTIAL — CLIENT DEMO",
             10.8, 7.1, 2.4, 0.38, font_size=7.5, color=MID_GREY, align=PP_ALIGN.RIGHT)

    # ── Save ───────────────────────────────────────────────────────────────────
    out_path = "10K_RAG_Pitch_Slide.pptx"
    prs.save(out_path)
    print(f"✅  Saved → {out_path}")
    return out_path


if __name__ == "__main__":
    create_slide()
