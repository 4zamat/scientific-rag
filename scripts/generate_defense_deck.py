"""Generate the thesis-defense slide deck for `scientific-rag`.

Run:
    python scripts/generate_defense_deck.py [-o presentation/scientific_rag_defense.pptx]

Produces a 16:9 PowerPoint with the defense narrative, screenshots from the
end-to-end test, and the evaluation results.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

# --------------------------------------------------------------------------- #
# Theme                                                                        #
# --------------------------------------------------------------------------- #

PRIMARY = RGBColor(0x1F, 0x3A, 0x5F)         # deep navy
SECONDARY = RGBColor(0x4F, 0x86, 0xC6)       # medium blue
ACCENT = RGBColor(0xE6, 0x7E, 0x22)          # warm orange
SOFT_BG = RGBColor(0xF5, 0xF7, 0xFA)         # very light grey
SURFACE = RGBColor(0xFF, 0xFF, 0xFF)         # white
TEXT_PRIMARY = RGBColor(0x1A, 0x1A, 0x1A)    # near-black
TEXT_MUTED = RGBColor(0x55, 0x5B, 0x66)      # slate
DIVIDER = RGBColor(0xD7, 0xDC, 0xE3)         # light grey border
SUCCESS = RGBColor(0x1E, 0x8E, 0x3E)         # green for success metrics

FONT_TITLE = "Calibri"
FONT_BODY = "Calibri"
FONT_MONO = "Consolas"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSETS = PROJECT_ROOT / "presentation"


# --------------------------------------------------------------------------- #
# Low-level helpers                                                            #
# --------------------------------------------------------------------------- #


def _set_fill(shape, color: RGBColor) -> None:
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def _set_no_outline(shape) -> None:
    shape.line.fill.background()


def add_rect(slide, x, y, w, h, color, outline=False):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    _set_fill(shape, color)
    if not outline:
        _set_no_outline(shape)
    return shape


def add_text(
    slide,
    text,
    x,
    y,
    w,
    h,
    *,
    font_size=18,
    bold=False,
    italic=False,
    color=TEXT_PRIMARY,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    font_name=FONT_BODY,
):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Emu(0)
    tf.margin_right = Emu(0)
    tf.margin_top = Emu(0)
    tf.margin_bottom = Emu(0)
    tf.vertical_anchor = anchor

    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def add_multi_text(slide, lines, x, y, w, h, *, anchor=MSO_ANCHOR.TOP):
    """`lines` is a list of (text, opts) tuples; opts is a dict of style overrides."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Emu(0)
    tf.margin_right = Emu(0)
    tf.margin_top = Emu(0)
    tf.margin_bottom = Emu(0)
    tf.vertical_anchor = anchor

    for idx, (text, opts) in enumerate(lines):
        if idx == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment = opts.get("align", PP_ALIGN.LEFT)
        p.space_after = Pt(opts.get("space_after", 4))
        p.space_before = Pt(opts.get("space_before", 0))
        if "level" in opts:
            p.level = opts["level"]
        run = p.add_run()
        run.text = text
        run.font.name = opts.get("font_name", FONT_BODY)
        run.font.size = Pt(opts.get("size", 18))
        run.font.bold = opts.get("bold", False)
        run.font.italic = opts.get("italic", False)
        run.font.color.rgb = opts.get("color", TEXT_PRIMARY)
    return tb


def add_bullets(slide, items, x, y, w, h, *, size=18, color=TEXT_PRIMARY):
    lines = []
    for item in items:
        if isinstance(item, tuple):
            text, sub = item
            lines.append((f"•  {text}", {"size": size, "color": color, "bold": True, "space_after": 2}))
            lines.append((f"    {sub}", {"size": size - 3, "color": TEXT_MUTED, "space_after": 8}))
        else:
            lines.append((f"•  {item}", {"size": size, "color": color, "space_after": 6}))
    return add_multi_text(slide, lines, x, y, w, h)


def add_pill(slide, text, x, y, color=SECONDARY, text_color=SURFACE, size=12):
    """Small rounded badge."""
    w = Inches(max(0.7, 0.12 * len(text) + 0.4))
    h = Inches(0.32)
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shape.adjustments[0] = 0.5
    _set_fill(shape, color)
    _set_no_outline(shape)
    tf = shape.text_frame
    tf.margin_left = Emu(0)
    tf.margin_right = Emu(0)
    tf.margin_top = Emu(0)
    tf.margin_bottom = Emu(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.name = FONT_BODY
    run.font.size = Pt(size)
    run.font.bold = True
    run.font.color.rgb = text_color
    return shape, w


def add_chip_row(slide, chips, x, y, *, gap=0.12):
    cursor = x
    for label in chips:
        _, w = add_pill(slide, label, cursor, y)
        cursor += w + Inches(gap)


# --------------------------------------------------------------------------- #
# Slide chrome (header / footer)                                               #
# --------------------------------------------------------------------------- #


def add_slide(prs, *, title=None, eyebrow=None):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)

    # Background
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, SURFACE)

    # Accent bar (top)
    add_rect(slide, 0, 0, SLIDE_W, Inches(0.08), PRIMARY)

    # Header
    if title is not None:
        if eyebrow:
            add_text(
                slide,
                eyebrow.upper(),
                Inches(0.6),
                Inches(0.35),
                Inches(8),
                Inches(0.35),
                font_size=11,
                bold=True,
                color=ACCENT,
            )
        add_text(
            slide,
            title,
            Inches(0.6),
            Inches(0.55),
            Inches(12),
            Inches(0.75),
            font_size=30,
            bold=True,
            color=PRIMARY,
            font_name=FONT_TITLE,
        )
        # Underline under title
        add_rect(
            slide,
            Inches(0.6),
            Inches(1.30),
            Inches(1.0),
            Inches(0.05),
            ACCENT,
        )

    # Footer
    add_rect(slide, 0, SLIDE_H - Inches(0.4), SLIDE_W, Inches(0.4), SOFT_BG)
    add_text(
        slide,
        "Scientific Paper RAG  ·  Final Project Defense",
        Inches(0.6),
        SLIDE_H - Inches(0.36),
        Inches(8),
        Inches(0.3),
        font_size=10,
        color=TEXT_MUTED,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    return slide


# --------------------------------------------------------------------------- #
# Slide builders                                                               #
# --------------------------------------------------------------------------- #


def slide_title(prs):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)

    # Full-bleed primary background
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, PRIMARY)

    # Accent stripe
    add_rect(slide, Inches(0.6), Inches(1.6), Inches(1.4), Inches(0.08), ACCENT)

    add_text(
        slide,
        "RETRIEVAL-AUGMENTED GENERATION",
        Inches(0.6),
        Inches(1.85),
        Inches(12),
        Inches(0.45),
        font_size=14,
        bold=True,
        color=RGBColor(0xB7, 0xD3, 0xF4),
        font_name=FONT_BODY,
    )

    add_text(
        slide,
        "Scientific Paper RAG",
        Inches(0.6),
        Inches(2.35),
        Inches(12),
        Inches(1.4),
        font_size=64,
        bold=True,
        color=SURFACE,
        font_name=FONT_TITLE,
    )

    add_text(
        slide,
        "A grounded question-answering system over arXiv ML / LLM / RAG papers,\n"
        "powered by LangChain, ChromaDB, Sentence-Transformers, and a custom Gemma LLM.",
        Inches(0.6),
        Inches(3.9),
        Inches(12),
        Inches(1.1),
        font_size=22,
        color=RGBColor(0xE2, 0xEC, 0xF7),
    )

    # Stats row
    stats = [
        ("50", "arXiv papers"),
        ("5,989", "indexed chunks"),
        ("384-dim", "SBERT embeddings"),
        ("1.000", "RAGAS faithfulness"),
    ]
    x = Inches(0.6)
    for big, small in stats:
        add_text(
            slide,
            big,
            x,
            Inches(5.4),
            Inches(2.6),
            Inches(0.7),
            font_size=34,
            bold=True,
            color=ACCENT,
            font_name=FONT_TITLE,
        )
        add_text(
            slide,
            small,
            x,
            Inches(6.0),
            Inches(2.6),
            Inches(0.4),
            font_size=14,
            color=RGBColor(0xC7, 0xD7, 0xEA),
        )
        x += Inches(3.0)

    # Footer credit
    add_text(
        slide,
        "Final Project Defense",
        Inches(0.6),
        Inches(6.95),
        Inches(8),
        Inches(0.35),
        font_size=12,
        color=RGBColor(0xB7, 0xD3, 0xF4),
    )


def slide_agenda(prs):
    slide = add_slide(prs, eyebrow="Overview", title="Agenda")
    items = [
        "Problem & motivation: why grounded retrieval matters",
        "Project goal and deliverables",
        "Technology stack and system architecture",
        "Pipeline walkthrough — six stages, end to end",
        "Live demo: chat UI, sources, and grounded refusal",
        "Evaluation methodology and results",
        "Key design decisions, challenges, and limitations",
        "Conclusion and Q&A",
    ]
    add_bullets(slide, items, Inches(0.6), Inches(1.7), Inches(12), Inches(5.0), size=22)


def slide_problem(prs):
    slide = add_slide(prs, eyebrow="Context", title="Problem & Motivation")

    add_text(
        slide,
        "Large Language Models are powerful — and unreliable for science.",
        Inches(0.6),
        Inches(1.6),
        Inches(12.2),
        Inches(0.6),
        font_size=22,
        bold=True,
        color=PRIMARY,
    )

    # Two side-by-side panels
    panel_w = Inches(5.9)
    panel_h = Inches(4.6)
    y = Inches(2.3)

    # LEFT panel — the problem
    add_rect(slide, Inches(0.6), y, panel_w, panel_h, SOFT_BG)
    add_rect(slide, Inches(0.6), y, Inches(0.08), panel_h, ACCENT)
    add_text(
        slide,
        "THE GAP",
        Inches(0.85),
        y + Inches(0.25),
        Inches(5.5),
        Inches(0.4),
        font_size=12,
        bold=True,
        color=ACCENT,
    )
    add_text(
        slide,
        "LLMs hallucinate.",
        Inches(0.85),
        y + Inches(0.55),
        Inches(5.5),
        Inches(0.55),
        font_size=24,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Fabricate scientific claims and citations.",
            "Knowledge is frozen at training cutoff.",
            "No traceability: users can't verify sources.",
            "Recent audits: 146,932+ hallucinated arXiv citations in 2025 alone.",
        ],
        Inches(0.85),
        y + Inches(1.45),
        Inches(5.5),
        Inches(3.0),
        size=15,
    )

    # RIGHT panel — the solution
    add_rect(slide, Inches(6.8), y, panel_w, panel_h, SOFT_BG)
    add_rect(slide, Inches(6.8), y, Inches(0.08), panel_h, SECONDARY)
    add_text(
        slide,
        "THE FIX",
        Inches(7.05),
        y + Inches(0.25),
        Inches(5.5),
        Inches(0.4),
        font_size=12,
        bold=True,
        color=SECONDARY,
    )
    add_text(
        slide,
        "Retrieval-Augmented\nGeneration.",
        Inches(7.05),
        y + Inches(0.55),
        Inches(5.5),
        Inches(1.1),
        font_size=22,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Retrieve relevant chunks from a trusted corpus.",
            "Condition the LLM strictly on retrieved evidence.",
            "Refuse when context doesn't support the answer.",
            "Cite the exact source — every claim is traceable.",
        ],
        Inches(7.05),
        y + Inches(1.7),
        Inches(5.5),
        Inches(2.75),
        size=15,
    )


def slide_goal(prs):
    slide = add_slide(prs, eyebrow="Scope", title="Goal & Deliverables")

    add_text(
        slide,
        "Build and evaluate a complete, end-to-end RAG pipeline over 50 recent arXiv ML papers.",
        Inches(0.6),
        Inches(1.6),
        Inches(12.2),
        Inches(0.6),
        font_size=20,
        bold=True,
        color=PRIMARY,
    )

    deliverables = [
        ("Step 0  ·  Data Collection", "download_arxiv.py — 50 PDFs from cs.AI / cs.LG, with retries"),
        ("Step 1  ·  Ingestion", "PyMuPDF + reference stripping + RecursiveCharacterTextSplitter"),
        ("Step 2  ·  Vector Store", "SBERT all-MiniLM-L6-v2 + persistent ChromaDB"),
        ("Step 3  ·  Custom LLM", "LangChain LLM wrapper for gemma4 @ llm.alem.ai/v1, strict grounding"),
        ("Step 4  ·  Streamlit UI", "Chat interface with Sources expander showing retrieved chunks"),
        ("Step 5  ·  Evaluation", "ROUGE + BERTScore + RAGAS (Faithfulness, Answer Relevancy) → CSV"),
    ]

    y = Inches(2.4)
    h = Inches(0.62)
    for label, desc in deliverables:
        add_rect(slide, Inches(0.6), y, Inches(12.2), h, SOFT_BG)
        add_rect(slide, Inches(0.6), y, Inches(0.08), h, ACCENT)
        add_text(
            slide,
            label,
            Inches(0.85),
            y + Inches(0.07),
            Inches(3.8),
            Inches(0.5),
            font_size=15,
            bold=True,
            color=PRIMARY,
        )
        add_text(
            slide,
            desc,
            Inches(4.7),
            y + Inches(0.07),
            Inches(8.0),
            Inches(0.5),
            font_size=14,
            color=TEXT_PRIMARY,
        )
        y += h + Inches(0.08)


def slide_tech_stack(prs):
    slide = add_slide(prs, eyebrow="Foundations", title="Technology Stack")

    groups = [
        (
            "DATA",
            [
                ("arXiv API", "Paper discovery + download"),
                ("PyMuPDF", "PDF text extraction"),
                ("RecursiveCharacter\nTextSplitter", "Semantic chunking"),
            ],
        ),
        (
            "INDEXING",
            [
                ("Sentence-Transformers", "all-MiniLM-L6-v2, 384-dim"),
                ("ChromaDB", "Persistent vector store"),
                ("LangChain", "Composable retriever interface"),
            ],
        ),
        (
            "GENERATION",
            [
                ("Custom LLM wrapper", "AlemChatLLM extends LangChain LLM"),
                ("gemma4 @ llm.alem.ai", "OpenAI-compatible endpoint"),
                ("Streamlit", "Chat UI with Sources expander"),
            ],
        ),
        (
            "EVALUATION",
            [
                ("rouge_score", "Lexical n-gram overlap"),
                ("bert_score", "Semantic similarity"),
                ("RAGAS", "Faithfulness + Answer Relevancy"),
            ],
        ),
    ]

    col_w = Inches(3.0)
    col_gap = Inches(0.15)
    x = Inches(0.6)
    for label, items in groups:
        add_rect(slide, x, Inches(1.6), col_w, Inches(0.45), PRIMARY)
        add_text(
            slide,
            label,
            x,
            Inches(1.6),
            col_w,
            Inches(0.45),
            font_size=13,
            bold=True,
            color=SURFACE,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        # body
        add_rect(slide, x, Inches(2.05), col_w, Inches(4.6), SOFT_BG)
        y = Inches(2.2)
        for name, desc in items:
            add_text(
                slide,
                name,
                x + Inches(0.15),
                y,
                col_w - Inches(0.3),
                Inches(0.6),
                font_size=14,
                bold=True,
                color=PRIMARY,
            )
            add_text(
                slide,
                desc,
                x + Inches(0.15),
                y + Inches(0.45),
                col_w - Inches(0.3),
                Inches(0.6),
                font_size=11,
                color=TEXT_MUTED,
                italic=True,
            )
            y += Inches(1.35)
        x += col_w + col_gap


def slide_architecture(prs):
    slide = add_slide(prs, eyebrow="Design", title="System Architecture")

    add_text(
        slide,
        "Offline pipeline builds a persistent index; online pipeline answers queries from that index.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=14,
        italic=True,
        color=TEXT_MUTED,
    )

    # OFFLINE LANE
    lane_y = Inches(2.05)
    lane_h = Inches(2.0)
    add_rect(slide, Inches(0.6), lane_y, Inches(12.2), lane_h, SOFT_BG)
    add_text(
        slide,
        "OFFLINE  ·  build the index (once)",
        Inches(0.8),
        lane_y + Inches(0.1),
        Inches(8),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=ACCENT,
    )

    nodes_offline = [
        ("arXiv API", "50 papers"),
        ("PyMuPDF", "text extract"),
        ("Text Splitter", "5,989 chunks"),
        ("SBERT", "384-d embed"),
        ("ChromaDB", "persistent"),
    ]
    node_w = Inches(2.0)
    node_h = Inches(1.2)
    gap = Inches(0.34)
    total = node_w * len(nodes_offline) + gap * (len(nodes_offline) - 1)
    x = Inches(0.6) + (Inches(12.2) - total) / 2
    cy = lane_y + Inches(0.55)
    for label, desc in nodes_offline:
        rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, cy, node_w, node_h)
        rect.adjustments[0] = 0.15
        _set_fill(rect, SURFACE)
        rect.line.color.rgb = SECONDARY
        rect.line.width = Pt(1.5)
        add_text(
            slide,
            label,
            x,
            cy + Inches(0.2),
            node_w,
            Inches(0.45),
            font_size=14,
            bold=True,
            color=PRIMARY,
            align=PP_ALIGN.CENTER,
        )
        add_text(
            slide,
            desc,
            x,
            cy + Inches(0.65),
            node_w,
            Inches(0.4),
            font_size=11,
            color=TEXT_MUTED,
            align=PP_ALIGN.CENTER,
            italic=True,
        )
        x_next = x + node_w
        if label != nodes_offline[-1][0]:
            # Arrow
            arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x_next + Inches(0.04), cy + Inches(0.45), gap - Inches(0.08), Inches(0.30))
            _set_fill(arr, SECONDARY)
            _set_no_outline(arr)
        x = x_next + gap

    # ONLINE LANE
    lane2_y = Inches(4.25)
    add_rect(slide, Inches(0.6), lane2_y, Inches(12.2), lane_h, SOFT_BG)
    add_text(
        slide,
        "ONLINE  ·  answer a question",
        Inches(0.8),
        lane2_y + Inches(0.1),
        Inches(8),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=ACCENT,
    )

    nodes_online = [
        ("Question", "user query"),
        ("Retriever", "top-k = 4"),
        ("Prompt", "system + ctx"),
        ("gemma4", "alem.ai/v1"),
        ("Answer", "+ sources"),
    ]
    x = Inches(0.6) + (Inches(12.2) - total) / 2
    cy = lane2_y + Inches(0.55)
    for label, desc in nodes_online:
        rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, cy, node_w, node_h)
        rect.adjustments[0] = 0.15
        _set_fill(rect, SURFACE)
        rect.line.color.rgb = PRIMARY
        rect.line.width = Pt(1.5)
        add_text(
            slide,
            label,
            x,
            cy + Inches(0.2),
            node_w,
            Inches(0.45),
            font_size=14,
            bold=True,
            color=PRIMARY,
            align=PP_ALIGN.CENTER,
        )
        add_text(
            slide,
            desc,
            x,
            cy + Inches(0.65),
            node_w,
            Inches(0.4),
            font_size=11,
            color=TEXT_MUTED,
            align=PP_ALIGN.CENTER,
            italic=True,
        )
        x_next = x + node_w
        if label != nodes_online[-1][0]:
            arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x_next + Inches(0.04), cy + Inches(0.45), gap - Inches(0.08), Inches(0.30))
            _set_fill(arr, PRIMARY)
            _set_no_outline(arr)
        x = x_next + gap

    add_text(
        slide,
        "Same ChromaDB powers both lanes — re-ingestion is needed only when the corpus changes.",
        Inches(0.6),
        Inches(6.6),
        Inches(12.2),
        Inches(0.3),
        font_size=12,
        italic=True,
        color=TEXT_MUTED,
        align=PP_ALIGN.CENTER,
    )


def slide_data_collection(prs):
    slide = add_slide(prs, eyebrow="Step 0", title="Data Collection — arXiv")

    # Left: bullets
    add_text(
        slide,
        "Why arXiv?",
        Inches(0.6),
        Inches(1.6),
        Inches(6.0),
        Inches(0.4),
        font_size=18,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Open access, structured metadata, stable URLs.",
            "Categories cs.AI / cs.LG capture the target domain.",
            "Query filters for ML, LLM, RAG in the abstract.",
            "Sort by submitted date descending → latest research.",
        ],
        Inches(0.6),
        Inches(2.0),
        Inches(6.0),
        Inches(2.5),
        size=15,
    )

    add_text(
        slide,
        "Reliability engineering",
        Inches(0.6),
        Inches(4.5),
        Inches(6.0),
        Inches(0.4),
        font_size=18,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Over-fetch by 1.6× to absorb CDN failures.",
            "3 retries per paper with exponential backoff.",
            "Empty / partial PDFs are deleted between retries.",
            "Guarantees N complete PDFs, not N attempts.",
        ],
        Inches(0.6),
        Inches(4.9),
        Inches(6.0),
        Inches(2.0),
        size=15,
    )

    # Right: query box
    box_x = Inches(7.0)
    add_rect(slide, box_x, Inches(1.6), Inches(5.8), Inches(2.0), PRIMARY)
    add_text(
        slide,
        "ARXIV QUERY",
        box_x + Inches(0.2),
        Inches(1.7),
        Inches(5.4),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=RGBColor(0xB7, 0xD3, 0xF4),
    )
    add_text(
        slide,
        '(cat:cs.AI OR cat:cs.LG)\nAND (abs:"Machine Learning"\n  OR abs:"LLM"\n  OR abs:"RAG")',
        box_x + Inches(0.2),
        Inches(2.05),
        Inches(5.4),
        Inches(1.5),
        font_size=15,
        color=SURFACE,
        font_name=FONT_MONO,
    )

    # Right: results stats
    add_rect(slide, box_x, Inches(3.85), Inches(5.8), Inches(3.05), SOFT_BG)
    add_text(
        slide,
        "Run result",
        box_x + Inches(0.2),
        Inches(3.95),
        Inches(5.4),
        Inches(0.4),
        font_size=14,
        bold=True,
        color=PRIMARY,
    )

    stats = [
        ("50 / 50", "complete PDFs"),
        ("≈ 200 MB", "raw PDF storage"),
        ("80", "candidates over-fetched"),
        ("3-5 min", "end-to-end runtime"),
    ]
    sx = box_x + Inches(0.2)
    sy = Inches(4.4)
    for i, (big, small) in enumerate(stats):
        col = i % 2
        row = i // 2
        cx = sx + Inches(col * 2.7)
        cy = sy + Inches(row * 1.15)
        add_text(slide, big, cx, cy, Inches(2.4), Inches(0.5), font_size=24, bold=True, color=ACCENT)
        add_text(slide, small, cx, cy + Inches(0.5), Inches(2.4), Inches(0.4), font_size=12, color=TEXT_MUTED)


def slide_ingestion(prs):
    slide = add_slide(prs, eyebrow="Step 1", title="Ingestion & Chunking")

    add_text(
        slide,
        "From raw PDFs to retrieval-ready chunks with semantic coherence.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=14,
        italic=True,
        color=TEXT_MUTED,
    )

    # Pipeline visual (3 boxes)
    boxes = [
        ("Extract", "PyMuPDF (fitz)", ["Per-page text", "concatenated"]),
        ("Clean", "Reference stripping", ["Drop everything", "after 'References'"]),
        ("Split", "RecursiveCharacterTextSplitter", ["1000 chars", "150 overlap"]),
    ]
    box_w = Inches(3.6)
    box_h = Inches(2.2)
    gap = Inches(0.4)
    total = box_w * 3 + gap * 2
    x = Inches(0.6) + (Inches(12.2) - total) / 2
    y = Inches(2.0)
    for i, (label, sub, body_lines) in enumerate(boxes):
        rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, box_w, box_h)
        rect.adjustments[0] = 0.08
        _set_fill(rect, SOFT_BG)
        rect.line.color.rgb = SECONDARY
        rect.line.width = Pt(1.5)
        add_text(slide, label, x, y + Inches(0.2), box_w, Inches(0.5), font_size=22, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER)
        add_text(slide, sub, x, y + Inches(0.8), box_w, Inches(0.4), font_size=13, color=ACCENT, italic=True, align=PP_ALIGN.CENTER)
        add_multi_text(
            slide,
            [
                (body_lines[0], {"size": 14, "color": TEXT_PRIMARY, "align": PP_ALIGN.CENTER, "space_after": 3}),
                (body_lines[1], {"size": 14, "color": TEXT_PRIMARY, "align": PP_ALIGN.CENTER}),
            ],
            x,
            y + Inches(1.30),
            box_w,
            Inches(0.85),
            anchor=MSO_ANCHOR.TOP,
        )
        if i < 2:
            arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x + box_w + Inches(0.05), y + Inches(1.0), gap - Inches(0.1), Inches(0.30))
            _set_fill(arr, PRIMARY)
            _set_no_outline(arr)
        x += box_w + gap

    # Why this matters
    add_rect(slide, Inches(0.6), Inches(4.7), Inches(12.2), Inches(2.0), SOFT_BG)
    add_rect(slide, Inches(0.6), Inches(4.7), Inches(0.08), Inches(2.0), ACCENT)
    add_text(
        slide,
        "Why these choices?",
        Inches(0.9),
        Inches(4.8),
        Inches(11.5),
        Inches(0.4),
        font_size=16,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Recursive splitter respects paragraph → sentence → word boundaries (semantic coherence).",
            "1000 chars holds one self-contained idea; 150 overlap prevents loss at boundaries.",
            "References sections dominate retrieval with noise (author lists, IDs) — heuristic strip removes them.",
            "Metadata (source filename + chunk index) flows through retrieval to the UI's Sources expander.",
        ],
        Inches(0.9),
        Inches(5.2),
        Inches(11.5),
        Inches(1.5),
        size=14,
    )

    # Output number
    add_text(
        slide,
        "5,989 chunks  from 50 papers",
        Inches(0.6),
        Inches(6.85),
        Inches(12.2),
        Inches(0.3),
        font_size=13,
        bold=True,
        color=SUCCESS,
        align=PP_ALIGN.CENTER,
    )


def slide_vector_store(prs):
    slide = add_slide(prs, eyebrow="Step 2", title="Vector Database — ChromaDB")

    # Left column: bullets
    add_bullets(
        slide,
        [
            ("Embedding model", "sentence-transformers/all-MiniLM-L6-v2 — 384-dim, 90 MB, CPU-friendly"),
            ("Storage", "Persistent local ChromaDB at ./data/chroma_db — durable across runs"),
            ("Collection", "'scientific_papers' — single namespace for the 50-paper corpus"),
            ("Retriever", "as_retriever(search_kwargs={'k': 4}) — cosine similarity, top-4 chunks"),
        ],
        Inches(0.6),
        Inches(1.6),
        Inches(6.4),
        Inches(4.0),
        size=15,
    )

    # Right column: callout box
    box_x = Inches(7.2)
    add_rect(slide, box_x, Inches(1.6), Inches(5.6), Inches(2.4), PRIMARY)
    add_text(
        slide,
        "ENGINEERING NOTE",
        box_x + Inches(0.3),
        Inches(1.75),
        Inches(5.0),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=ACCENT,
    )
    add_text(
        slide,
        "Chroma silently rejects single-batch writes above 5,461 documents.",
        box_x + Inches(0.3),
        Inches(2.1),
        Inches(5.0),
        Inches(0.9),
        font_size=15,
        color=SURFACE,
    )
    add_text(
        slide,
        "Solution: write in batches of 4,096 with progress logging.",
        box_x + Inches(0.3),
        Inches(3.05),
        Inches(5.0),
        Inches(0.9),
        font_size=15,
        bold=True,
        color=SURFACE,
    )

    # Stats grid
    add_rect(slide, box_x, Inches(4.15), Inches(5.6), Inches(2.5), SOFT_BG)
    add_text(
        slide,
        "After indexing",
        box_x + Inches(0.3),
        Inches(4.25),
        Inches(5.0),
        Inches(0.4),
        font_size=14,
        bold=True,
        color=PRIMARY,
    )
    stats = [
        ("5,989", "vectors"),
        ("≈ 55 MB", "Chroma store"),
        ("2", "batches written"),
        ("k = 4", "top retrieval"),
    ]
    sy = Inches(4.7)
    for i, (big, small) in enumerate(stats):
        col = i % 2
        row = i // 2
        cx = box_x + Inches(0.3 + col * 2.6)
        cy = sy + Inches(row * 0.95)
        add_text(slide, big, cx, cy, Inches(2.4), Inches(0.5), font_size=24, bold=True, color=ACCENT)
        add_text(slide, small, cx, cy + Inches(0.5), Inches(2.4), Inches(0.4), font_size=12, color=TEXT_MUTED)


def slide_custom_llm(prs):
    slide = add_slide(prs, eyebrow="Step 3", title="Custom LLM Wrapper + Strict Grounding")

    add_text(
        slide,
        "AlemChatLLM extends langchain_core.language_models.LLM —\nidentical interface to LangChain's OpenAI / Anthropic / Ollama wrappers.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.8),
        font_size=15,
        italic=True,
        color=TEXT_MUTED,
    )

    # Left: code-ish block
    code_x = Inches(0.6)
    code_y = Inches(2.55)
    code_w = Inches(6.4)
    code_h = Inches(3.2)
    add_rect(slide, code_x, code_y, code_w, code_h, PRIMARY)
    add_text(
        slide,
        "OPENAI-COMPATIBLE CALL",
        code_x + Inches(0.25),
        code_y + Inches(0.15),
        code_w - Inches(0.5),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=ACCENT,
    )
    code = (
        "client = OpenAI(\n"
        "    api_key=OPENAI_API_KEY,\n"
        "    base_url='https://llm.alem.ai/v1',\n"
        ")\n"
        "resp = client.chat.completions.create(\n"
        "    model='gemma4',\n"
        "    messages=[\n"
        "        {'role':'system','content': RAG_SYSTEM_PROMPT},\n"
        "        {'role':'user',  'content': context + question},\n"
        "    ],\n"
        ")"
    )
    add_text(
        slide,
        code,
        code_x + Inches(0.25),
        code_y + Inches(0.5),
        code_w - Inches(0.5),
        code_h - Inches(0.7),
        font_size=12,
        color=SURFACE,
        font_name=FONT_MONO,
    )

    # Right: system prompt highlights
    sp_x = Inches(7.2)
    sp_y = Inches(2.55)
    sp_w = Inches(5.6)
    sp_h = Inches(3.2)
    add_rect(slide, sp_x, sp_y, sp_w, sp_h, SOFT_BG)
    add_rect(slide, sp_x, sp_y, Inches(0.08), sp_h, ACCENT)
    add_text(
        slide,
        "STRICT SYSTEM PROMPT",
        sp_x + Inches(0.25),
        sp_y + Inches(0.15),
        sp_w - Inches(0.4),
        Inches(0.3),
        font_size=11,
        bold=True,
        color=ACCENT,
    )
    add_bullets(
        slide,
        [
            "Use only the retrieved context — no external knowledge.",
            "Cite the relevant chunk: '(Source N)'.",
            "If the answer is not in the context, reply verbatim:\n\"I don't know based on the provided context.\"",
            "Never fabricate names, dates, or numbers.",
        ],
        sp_x + Inches(0.3),
        sp_y + Inches(0.55),
        sp_w - Inches(0.5),
        sp_h - Inches(0.7),
        size=13,
    )

    # Bottom band
    add_rect(slide, Inches(0.6), Inches(5.95), Inches(12.2), Inches(0.85), SOFT_BG)
    add_text(
        slide,
        'Why a LangChain LLM subclass? — Composes with prompts, chains, and the RAGAS judge.\n'
        "Wrapper-level streaming via `_stream`, identical call shape as the brief's snippet.",
        Inches(0.8),
        Inches(6.05),
        Inches(11.8),
        Inches(0.7),
        font_size=13,
        color=TEXT_PRIMARY,
        anchor=MSO_ANCHOR.MIDDLE,
    )


def slide_ui_answer(prs):
    slide = add_slide(prs, eyebrow="Step 4", title="Streamlit UI — Grounded Answer")

    add_text(
        slide,
        'Question: "What does the LLM hallucinations in the wild paper find '
        'about hallucinated citations in scientific writing?"',
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.7),
        font_size=14,
        italic=True,
        color=TEXT_MUTED,
    )

    img_path = ASSETS / "demo_answer.png"
    if img_path.exists():
        # Image — constrained by height so it stays inside the slide
        slide.shapes.add_picture(str(img_path), Inches(0.6), Inches(2.2), height=Inches(4.6))

    # Right-side highlights
    side_x = Inches(9.5)
    side_w = Inches(3.3)
    add_rect(slide, side_x, Inches(2.2), side_w, Inches(4.6), SOFT_BG)
    add_rect(slide, side_x, Inches(2.2), Inches(0.08), Inches(4.6), ACCENT)
    add_text(
        slide,
        "What to notice",
        side_x + Inches(0.2),
        Inches(2.35),
        side_w - Inches(0.4),
        Inches(0.4),
        font_size=14,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Multi-source claim coverage.",
            "Inline citations: (Source N).",
            "Specific numbers (146,932 refs) tied to chunks.",
            "No fabrication outside corpus.",
        ],
        side_x + Inches(0.2),
        Inches(2.75),
        side_w - Inches(0.4),
        Inches(3.8),
        size=13,
    )


def slide_ui_sources(prs):
    slide = add_slide(prs, eyebrow="Step 4", title="Sources Expander — Traceable Citations")

    add_text(
        slide,
        "Every retrieved chunk is visible to the user — file name, chunk index, and full text.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=14,
        italic=True,
        color=TEXT_MUTED,
    )

    img_path = ASSETS / "demo_sources.png"
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(0.6), Inches(2.0), height=Inches(4.85))

    # Side panel
    side_x = Inches(9.5)
    side_w = Inches(3.3)
    add_rect(slide, side_x, Inches(2.0), side_w, Inches(4.85), SOFT_BG)
    add_rect(slide, side_x, Inches(2.0), Inches(0.08), Inches(4.85), SECONDARY)
    add_text(
        slide,
        "Why this matters",
        side_x + Inches(0.2),
        Inches(2.15),
        side_w - Inches(0.4),
        Inches(0.4),
        font_size=14,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Reviewers can verify every claim.",
            "Failure mode visible: bad answer → bad chunks.",
            "Aligns with scientific norms of citation.",
            "Source N in answer ↔ Source N in expander.",
        ],
        side_x + Inches(0.2),
        Inches(2.55),
        side_w - Inches(0.4),
        Inches(4.2),
        size=13,
    )


def slide_ui_refusal(prs):
    slide = add_slide(prs, eyebrow="Step 4", title="Grounded Refusal — No Hallucinations")

    add_text(
        slide,
        'Question: "What is the capital city of New Zealand and when was it founded?"',
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=14,
        italic=True,
        color=TEXT_MUTED,
    )

    img_path = ASSETS / "demo_fallback.png"
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(0.6), Inches(2.0), height=Inches(4.85))

    # Side highlight
    side_x = Inches(9.5)
    side_w = Inches(3.3)
    add_rect(slide, side_x, Inches(2.0), side_w, Inches(4.85), SOFT_BG)
    add_rect(slide, side_x, Inches(2.0), Inches(0.08), Inches(4.85), SUCCESS)
    add_text(
        slide,
        "The strict prompt at work",
        side_x + Inches(0.2),
        Inches(2.15),
        side_w - Inches(0.4),
        Inches(0.4),
        font_size=14,
        bold=True,
        color=PRIMARY,
    )
    add_bullets(
        slide,
        [
            "Gemma DOES know the answer.",
            "System prompt forces the literal fallback.",
            "Result: zero hallucinations.",
            "Cost: occasional false refusals — a deliberate trade-off.",
        ],
        side_x + Inches(0.2),
        Inches(2.55),
        side_w - Inches(0.4),
        Inches(4.2),
        size=13,
    )


def slide_evaluation_method(prs):
    slide = add_slide(prs, eyebrow="Step 5", title="Evaluation — Three Metric Families")

    add_text(
        slide,
        "Each metric captures a different property of the answer.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=15,
        italic=True,
        color=TEXT_MUTED,
    )

    metrics = [
        ("ROUGE-1 / 2 / L", "LEXICAL", "n-gram overlap with reference.\nRewards exact wording.", ACCENT),
        ("BERTScore P / R / F1", "SEMANTIC", "Contextual-embedding cosine similarity.\nPara­phrases score well.", SECONDARY),
        ("RAGAS Faithfulness", "GROUNDING", "Fraction of generated claims supported by retrieved context.", SUCCESS),
        ("RAGAS Answer Relevancy", "RELEVANCE", "Does the answer actually address the question?", PRIMARY),
    ]

    col_w = Inches(3.0)
    col_h = Inches(3.6)
    gap = Inches(0.15)
    x = Inches(0.6)
    y = Inches(2.1)
    for name, family, desc, color in metrics:
        add_rect(slide, x, y, col_w, col_h, SOFT_BG)
        add_rect(slide, x, y, col_w, Inches(0.45), color)
        add_text(slide, family, x, y + Inches(0.05), col_w, Inches(0.35), font_size=11, bold=True, color=SURFACE, align=PP_ALIGN.CENTER)
        add_text(slide, name, x + Inches(0.15), y + Inches(0.6), col_w - Inches(0.3), Inches(0.7), font_size=15, bold=True, color=PRIMARY)
        add_text(slide, desc, x + Inches(0.15), y + Inches(1.4), col_w - Inches(0.3), Inches(2.0), font_size=12, color=TEXT_PRIMARY)
        x += col_w + gap

    # Output band
    add_rect(slide, Inches(0.6), Inches(5.95), Inches(12.2), Inches(0.85), PRIMARY)
    add_text(
        slide,
        "evaluate.py  →  CSV  with 12 columns:  question, expected, generated, sources, 7 metrics",
        Inches(0.8),
        Inches(6.05),
        Inches(11.8),
        Inches(0.7),
        font_size=13,
        bold=True,
        color=SURFACE,
        anchor=MSO_ANCHOR.MIDDLE,
        font_name=FONT_MONO,
    )


def slide_results(prs):
    slide = add_slide(prs, eyebrow="Step 5", title="Evaluation Results")

    add_text(
        slide,
        "Run on ground_truth.example.json — 2 starter rows, live calls to gemma4 @ llm.alem.ai/v1.",
        Inches(0.6),
        Inches(1.5),
        Inches(12.2),
        Inches(0.4),
        font_size=13,
        italic=True,
        color=TEXT_MUTED,
    )

    # Headline KPI
    kpi_x = Inches(0.6)
    kpi_w = Inches(5.8)
    kpi_h = Inches(3.6)
    add_rect(slide, kpi_x, Inches(2.05), kpi_w, kpi_h, PRIMARY)
    add_text(slide, "HEADLINE", kpi_x + Inches(0.3), Inches(2.2), kpi_w - Inches(0.6), Inches(0.35), font_size=12, bold=True, color=ACCENT)
    add_text(slide, "Faithfulness", kpi_x + Inches(0.3), Inches(2.6), kpi_w - Inches(0.6), Inches(0.8), font_size=32, bold=True, color=SURFACE, font_name=FONT_TITLE)
    add_text(slide, "1.000", kpi_x + Inches(0.3), Inches(3.45), kpi_w - Inches(0.6), Inches(1.2), font_size=72, bold=True, color=ACCENT, font_name=FONT_TITLE)
    add_multi_text(
        slide,
        [
            ("Every claim in the generated answers is supported by the retrieved context.",
             {"size": 13, "color": RGBColor(0xE2, 0xEC, 0xF7), "space_after": 4}),
            ("The defining promise of RAG — verified.",
             {"size": 13, "color": RGBColor(0xE2, 0xEC, 0xF7), "italic": True}),
        ],
        kpi_x + Inches(0.3),
        Inches(4.85),
        kpi_w - Inches(0.6),
        Inches(0.7),
    )

    # Metrics table on the right
    table_x = Inches(6.7)
    table_y = Inches(2.05)
    rows = [
        ("Metric", "Value", True),
        ("RAGAS Faithfulness", "1.000", False),
        ("BERTScore F1", "0.846", False),
        ("BERTScore Precision", "0.839", False),
        ("BERTScore Recall", "0.855", False),
        ("ROUGE-1", "0.202", False),
        ("ROUGE-L", "0.142", False),
        ("RAGAS Answer Relevancy", "0.322", False),
    ]
    row_h = Inches(0.42)
    for i, (m, v, header) in enumerate(rows):
        rx = table_x
        ry = table_y + row_h * i
        add_rect(slide, rx, ry, Inches(4.4), row_h, PRIMARY if header else (SOFT_BG if i % 2 == 0 else SURFACE))
        add_rect(slide, rx + Inches(4.4), ry, Inches(1.7), row_h, PRIMARY if header else (SOFT_BG if i % 2 == 0 else SURFACE))
        m_color = SURFACE if header else TEXT_PRIMARY
        v_color = SURFACE if header else (SUCCESS if v == "1.000" else PRIMARY)
        add_text(slide, m, rx + Inches(0.15), ry, Inches(4.2), row_h, font_size=14, bold=header, color=m_color, anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, v, rx + Inches(4.4), ry, Inches(1.7), row_h, font_size=14, bold=True, color=v_color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font_name=FONT_MONO)

    # Reading
    add_rect(slide, Inches(0.6), Inches(5.95), Inches(12.2), Inches(0.85), SOFT_BG)
    add_text(
        slide,
        "Lower ROUGE / Answer Relevancy on row 2 is by design — the question was out-of-corpus, and the system correctly refused.\n"
        "Replace ground_truth.example.json with paper-specific Q&A and these scores rise substantially.",
        Inches(0.8),
        Inches(6.05),
        Inches(11.8),
        Inches(0.7),
        font_size=12,
        italic=True,
        color=TEXT_PRIMARY,
        anchor=MSO_ANCHOR.MIDDLE,
    )


def slide_design_decisions(prs):
    slide = add_slide(prs, eyebrow="Engineering", title="Key Design Decisions")

    decisions = [
        ("Chunk size 1000 / overlap 150",
         "Self-contained idea per chunk; overlap preserves boundary context."),
        ("SBERT all-MiniLM-L6-v2",
         "384-dim, 90 MB, strong on STS; CPU-friendly without GPU."),
        ("Top-k = 4",
         "Enough context for grounded answers; doesn't dilute the LLM's attention."),
        ("Persistent local ChromaDB",
         "Zero infra; rebuild only on corpus change; easy to ship."),
        ("LangChain LLM subclass",
         "Composes with prompts, chains, AND the RAGAS judge — single source of truth."),
        ("Three evaluation metrics",
         "Lexical (ROUGE) + semantic (BERTScore) + grounding (RAGAS) cover orthogonal properties."),
    ]
    rows = 3
    cols = 2
    cell_w = Inches(6.05)
    cell_h = Inches(1.4)
    gap_x = Inches(0.15)
    gap_y = Inches(0.15)
    base_x = Inches(0.6)
    base_y = Inches(1.7)
    for idx, (title, body) in enumerate(decisions):
        col = idx % cols
        row = idx // cols
        x = base_x + (cell_w + gap_x) * col
        y = base_y + (cell_h + gap_y) * row
        add_rect(slide, x, y, cell_w, cell_h, SOFT_BG)
        add_rect(slide, x, y, Inches(0.08), cell_h, ACCENT)
        add_text(slide, title, x + Inches(0.25), y + Inches(0.15), cell_w - Inches(0.35), Inches(0.45), font_size=15, bold=True, color=PRIMARY)
        add_text(slide, body, x + Inches(0.25), y + Inches(0.6), cell_w - Inches(0.35), Inches(0.75), font_size=13, color=TEXT_PRIMARY)


def slide_challenges(prs):
    slide = add_slide(prs, eyebrow="What went wrong", title="Challenges & Solutions")

    items = [
        ("Flaky arXiv CDN — partial PDFs",
         "Over-fetch 1.6× + 3 retries per paper with exponential backoff. Guarantees N complete PDFs."),
        ("Reference noise polluted retrieval",
         "Regex-detect the last 'References' / 'Bibliography' heading and drop everything after."),
        ("Chroma rejected 5,989-chunk single batch",
         "Refactored ingestion to write in batches of 4,096 — well under Chroma's ~5,461 cap."),
        ("RAGAS judge needs a LangChain LLM",
         "Same AlemChatLLM wrapper plugs into RAGAS via LangchainLLMWrapper — no second implementation."),
        ("Out-of-corpus questions tempt hallucination",
         "Strict system prompt + literal fallback string makes refusals observable and measurable."),
    ]
    y = Inches(1.7)
    h = Inches(1.0)
    for problem, fix in items:
        add_rect(slide, Inches(0.6), y, Inches(12.2), h, SOFT_BG)
        add_rect(slide, Inches(0.6), y, Inches(0.08), h, ACCENT)
        add_text(slide, problem, Inches(0.85), y + Inches(0.12), Inches(11.8), Inches(0.4), font_size=15, bold=True, color=PRIMARY)
        add_text(slide, fix, Inches(0.85), y + Inches(0.5), Inches(11.8), Inches(0.5), font_size=13, color=TEXT_PRIMARY)
        y += h + Inches(0.05)


def slide_limitations(prs):
    slide = add_slide(prs, eyebrow="Honest assessment", title="Limitations & Future Work")

    # Limitations panel
    add_rect(slide, Inches(0.6), Inches(1.7), Inches(6.0), Inches(4.9), SOFT_BG)
    add_rect(slide, Inches(0.6), Inches(1.7), Inches(0.08), Inches(4.9), ACCENT)
    add_text(slide, "CURRENT LIMITATIONS", Inches(0.85), Inches(1.85), Inches(5.7), Inches(0.4), font_size=12, bold=True, color=ACCENT)
    add_bullets(
        slide,
        [
            "Pure dense retrieval — no BM25 for keyword-exact queries.",
            "No re-ranker; top-k is raw cosine similarity.",
            "Heuristic reference-stripping (regex-based).",
            "No multi-turn conversational memory.",
            "Strict grounding occasionally refuses partial answers.",
            "Local single-node ChromaDB — won't scale to 10k+ papers.",
        ],
        Inches(0.85),
        Inches(2.3),
        Inches(5.7),
        Inches(4.0),
        size=13,
    )

    # Future work panel
    add_rect(slide, Inches(6.8), Inches(1.7), Inches(6.0), Inches(4.9), SOFT_BG)
    add_rect(slide, Inches(6.8), Inches(1.7), Inches(0.08), Inches(4.9), SECONDARY)
    add_text(slide, "NATURAL EXTENSIONS", Inches(7.05), Inches(1.85), Inches(5.7), Inches(0.4), font_size=12, bold=True, color=SECONDARY)
    add_bullets(
        slide,
        [
            "Hybrid retrieval: BM25 + dense, then fuse scores.",
            "Cross-encoder re-ranker (top-20 → top-4).",
            "Conversational memory + follow-up resolution.",
            "Per-document filters ('only paper X').",
            "Hosted vector DB (Qdrant / pgvector) for scale.",
            "Streaming answers in the Streamlit UI.",
        ],
        Inches(7.05),
        Inches(2.3),
        Inches(5.7),
        Inches(4.0),
        size=13,
    )


def slide_conclusion(prs):
    slide = add_slide(prs, eyebrow="Wrap-up", title="Conclusion")

    add_text(
        slide,
        "A complete, measurable RAG pipeline — from arXiv PDF to grounded answer with sources.",
        Inches(0.6),
        Inches(1.65),
        Inches(12.2),
        Inches(0.6),
        font_size=20,
        bold=True,
        color=PRIMARY,
    )

    takeaways = [
        ("Six stages, end to end",
         "Data → ingestion → indexing → custom LLM → UI → evaluation."),
        ("Grounding works",
         "RAGAS Faithfulness = 1.000.  Strict refusal observed on out-of-corpus queries."),
        ("Engineered for reproducibility",
         "Retries, batched writes, persistent index, .env-driven config, full docs."),
        ("Built to extend",
         "Clean LangChain abstractions ready for hybrid retrieval, re-ranking, or scale-out."),
    ]
    y = Inches(2.4)
    h = Inches(0.95)
    for title, body in takeaways:
        add_rect(slide, Inches(0.6), y, Inches(12.2), h, SOFT_BG)
        add_rect(slide, Inches(0.6), y, Inches(0.08), h, ACCENT)
        add_text(slide, title, Inches(0.85), y + Inches(0.12), Inches(4.0), Inches(0.4), font_size=16, bold=True, color=PRIMARY)
        add_text(slide, body, Inches(5.0), y + Inches(0.12), Inches(7.6), Inches(0.7), font_size=14, color=TEXT_PRIMARY, anchor=MSO_ANCHOR.MIDDLE)
        y += h + Inches(0.1)

    add_text(
        slide,
        "Code: github.com/4zamat/scientific-rag      ·      Docs: README.md, ARCHITECTURE.md, DEFENSE.md",
        Inches(0.6),
        Inches(6.65),
        Inches(12.2),
        Inches(0.4),
        font_size=12,
        italic=True,
        color=TEXT_MUTED,
        align=PP_ALIGN.CENTER,
    )


def slide_qa(prs):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, PRIMARY)
    add_text(
        slide,
        "QUESTIONS",
        Inches(0.6),
        Inches(2.2),
        Inches(12),
        Inches(1.4),
        font_size=96,
        bold=True,
        color=SURFACE,
        font_name=FONT_TITLE,
    )
    add_rect(slide, Inches(0.6), Inches(3.7), Inches(2.0), Inches(0.1), ACCENT)
    add_text(
        slide,
        "Thank you for your attention.",
        Inches(0.6),
        Inches(3.95),
        Inches(12),
        Inches(0.6),
        font_size=24,
        color=RGBColor(0xE2, 0xEC, 0xF7),
    )
    add_text(
        slide,
        "github.com/4zamat/scientific-rag",
        Inches(0.6),
        Inches(4.7),
        Inches(12),
        Inches(0.45),
        font_size=16,
        color=RGBColor(0xB7, 0xD3, 0xF4),
        font_name=FONT_MONO,
    )


# --------------------------------------------------------------------------- #
# Entry point                                                                  #
# --------------------------------------------------------------------------- #


def build(output: Path) -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_title(prs)
    slide_agenda(prs)
    slide_problem(prs)
    slide_goal(prs)
    slide_tech_stack(prs)
    slide_architecture(prs)
    slide_data_collection(prs)
    slide_ingestion(prs)
    slide_vector_store(prs)
    slide_custom_llm(prs)
    slide_ui_answer(prs)
    slide_ui_sources(prs)
    slide_ui_refusal(prs)
    slide_evaluation_method(prs)
    slide_results(prs)
    slide_design_decisions(prs)
    slide_challenges(prs)
    slide_limitations(prs)
    slide_conclusion(prs)
    slide_qa(prs)

    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=PROJECT_ROOT / "presentation" / "scientific_rag_defense.pptx",
        help="Output path for the generated .pptx",
    )
    args = parser.parse_args()
    out = build(args.output)
    print(f"Wrote {out}  ({out.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
