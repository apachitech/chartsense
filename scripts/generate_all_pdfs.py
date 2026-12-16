"""Generate Large-Print, High-Contrast (low-vision accessible) PDFs for all root .md files."""

import html
import re
import sys
import textwrap
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import generate_how_to_use_pdf  # noqa: E402

TARGET_MD_FILES = [
    ("README.md", "ChartSense — Project Overview & Setup Guide"),
    ("GEMINI-API-KEY.md", "ChartSense — Gemini API Key Setup Guide"),
    ("MT5-SETUP.md", "ChartSense — MT5 & Deriv Setup Guide"),
    ("SUPABASE-DEPLOY.md", "ChartSense — Supabase Serverless Deployment Guide"),
]

_INLINE_TOKEN_RE = re.compile(
    r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))"
)


def _format_inline(text: str) -> str:
    """Convert markdown inline spans to ReportLab-safe XML without broken nested tags."""
    out: list[str] = []
    pos = 0
    for m in _INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            out.append(html.escape(text[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("`") and tok.endswith("`"):
            inner = html.escape(tok[1:-1])
            out.append(
                f"<font name='Courier-Bold' color='#0B5C73'>{inner}</font>"
            )
        elif tok.startswith("**") and tok.endswith("**"):
            inner = _format_inline(tok[2:-2])
            out.append(f"<b>{inner}</b>")
        elif tok.startswith("*") and tok.endswith("*"):
            inner = _format_inline(tok[1:-1])
            out.append(f"<i>{inner}</i>")
        elif tok.startswith("["):
            lm = re.match(r"^\[([^\]]+)\]\(([^)]+)\)$", tok)
            if lm:
                label = html.escape(lm.group(1))
                url = html.escape(lm.group(2))
                if url.startswith("http://") or url.startswith("https://"):
                    out.append(f"<font color='#0369A1'><u>{label}</u></font> ({url})")
                else:
                    out.append(f"<b>{label}</b>")
            else:
                out.append(html.escape(tok))
        pos = m.end()
    if pos < len(text):
        out.append(html.escape(text[pos:]))
    return "".join(out)


def _wrap_code_block(code_lines: list[str], max_cols: int = 68) -> str:
    wrapped: list[str] = []
    for raw_line in code_lines:
        # Replace Unicode box-drawing chars unsupported by built-in Courier
        line = (
            raw_line.replace("├── ", "|-- ")
            .replace("└── ", "`-- ")
            .replace("│   ", "|   ")
            .replace("│", "|")
            .replace("─", "-")
        )
        if not line.strip():
            wrapped.append("")
            continue
        if len(line) <= max_cols:
            wrapped.append(line)
        else:
            wrapped.extend(
                textwrap.wrap(
                    line,
                    width=max_cols,
                    break_long_words=True,
                    break_on_hyphens=False,
                    subsequent_indent="  ",
                )
            )
    return "\n".join(wrapped)


def _parse_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator_row(line: str) -> bool:
    cells = _parse_table_row(line)
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", c.replace(" ", "")) for c in cells)


def _make_footer(doc_title: str):
    def _add_footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#334155"))
        canvas.setLineWidth(1.0)
        canvas.line(0.65 * inch, 0.62 * inch, letter[0] - 0.65 * inch, 0.62 * inch)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.setFillColor(colors.HexColor("#0F172A"))
        canvas.drawString(0.65 * inch, 0.40 * inch, f"{doc_title} (Large-Print Edition)")
        canvas.drawRightString(letter[0] - 0.65 * inch, 0.40 * inch, f"Page {doc.page}")
        canvas.restoreState()

    return _add_footer


def render_markdown_to_large_pdf(md_path: Path, pdf_path: Path, doc_title: str) -> None:
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "LargeBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=15,
        leading=21.5,
        textColor=colors.black,
        spaceAfter=10,
    )
    list_style = ParagraphStyle(
        "LargeList",
        parent=body_style,
        leftIndent=18,
        firstLineIndent=-12,
        spaceAfter=7,
    )
    h1_style = ParagraphStyle(
        "LargeH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=26,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "LargeH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=22,
        textColor=colors.HexColor("#0B5C73"),
        spaceBefore=12,
        spaceAfter=6,
    )
    h3_style = ParagraphStyle(
        "LargeH3",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=15.5,
        leading=20,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=10,
        spaceAfter=5,
    )
    code_style = ParagraphStyle(
        "LargeCode",
        parent=styles["Code"],
        fontName="Courier-Bold",
        fontSize=11.5,
        leading=16,
        textColor=colors.HexColor("#0F172A"),
    )
    callout_style = ParagraphStyle(
        "LargeCallout",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14.5,
        leading=20.5,
        textColor=colors.HexColor("#451A03"),
    )
    cell_style = ParagraphStyle(
        "LargeCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=13,
        leading=17.5,
        textColor=colors.black,
    )
    cell_hdr_style = ParagraphStyle(
        "LargeCellHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        leading=18,
        textColor=colors.white,
    )
    banner_kicker = ParagraphStyle(
        "BannerKicker",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#38E8FF"),
        spaceAfter=6,
    )
    banner_title = ParagraphStyle(
        "BannerTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=29,
        textColor=colors.white,
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.82 * inch,
        title=doc_title,
        author="ChartSense",
    )

    avail_w = letter[0] - 1.3 * inch
    story = []

    raw_lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    banner_rendered = False

    while i < len(raw_lines):
        line = raw_lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            story.append(Spacer(1, 4))
            story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#334155"), spaceAfter=10))
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < len(raw_lines) and not raw_lines[i].strip().startswith("```"):
                code_lines.append(raw_lines[i])
                i += 1
            i += 1  # skip closing ```
            wrapped_code = _wrap_code_block(code_lines, max_cols=66)
            code_tbl = Table([[Preformatted(wrapped_code, code_style)]], colWidths=[avail_w])
            code_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                        ("LINEBEFORE", (0, 0), (0, -1), 4, colors.HexColor("#0284C7")),
                        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#94A3B8")),
                        ("TOPPADDING", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                        ("LEFTPADDING", (0, 0), (-1, -1), 12),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ]
                )
            )
            story.append(code_tbl)
            story.append(Spacer(1, 10))
            continue

        # Headings
        if stripped.startswith("# "):
            heading_text = html.escape(stripped[2:].strip())
            if not banner_rendered:
                banner_rendered = True
                banner_tbl = Table(
                    [
                        [
                            [
                                Paragraph("CHARTSENSE · LARGE-PRINT EDITION", banner_kicker),
                                Paragraph(heading_text, banner_title),
                            ]
                        ]
                    ],
                    colWidths=[avail_w],
                )
                banner_tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                            ("TOPPADDING", (0, 0), (-1, -1), 16),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
                            ("LEFTPADDING", (0, 0), (-1, -1), 18),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                        ]
                    )
                )
                story.append(banner_tbl)
                story.append(Spacer(1, 12))
            else:
                story.append(Paragraph(heading_text, h1_style))
            i += 1
            continue

        if stripped.startswith("## "):
            story.append(Paragraph(_format_inline(stripped[3:].strip()), h1_style))
            story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#0F172A"), spaceAfter=8))
            i += 1
            continue

        if stripped.startswith("### "):
            story.append(Paragraph(_format_inline(stripped[4:].strip()), h2_style))
            i += 1
            continue

        if stripped.startswith("#### "):
            story.append(Paragraph(_format_inline(stripped[5:].strip()), h3_style))
            i += 1
            continue

        # Blockquote -> Callout box
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < len(raw_lines) and raw_lines[i].strip().startswith(">"):
                quote_lines.append(raw_lines[i].strip().lstrip(">").strip())
                i += 1
            quote_text = " ".join(quote_lines)
            q_tbl = Table([[Paragraph(_format_inline(quote_text), callout_style)]], colWidths=[avail_w])
            q_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                        ("BOX", (0, 0), (-1, -1), 2, colors.HexColor("#D97706")),
                        ("TOPPADDING", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                        ("LEFTPADDING", (0, 0), (-1, -1), 12),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ]
                )
            )
            story.append(q_tbl)
            story.append(Spacer(1, 10))
            continue

        # Markdown table
        if (
            "|" in stripped
            and i + 1 < len(raw_lines)
            and _is_separator_row(raw_lines[i + 1])
        ):
            header = _parse_table_row(raw_lines[i])
            i += 2  # skip header + separator
            rows: list[list[str]] = [header]
            while i < len(raw_lines) and "|" in raw_lines[i].strip():
                rows.append(_parse_table_row(raw_lines[i]))
                i += 1

            num_cols = max(len(r) for r in rows)
            norm_rows = [r + [""] * (num_cols - len(r)) for r in rows]

            # Proportional column widths from average cell length
            weights = []
            for c_idx in range(num_cols):
                max_len = max(len(r[c_idx]) for r in norm_rows)
                weights.append(max(16, min(max_len, 45)))
            total_w = sum(weights)
            col_widths = [avail_w * (w / total_w) for w in weights]

            tbl_data = [
                [
                    Paragraph(
                        _format_inline(cell),
                        cell_hdr_style if r_idx == 0 else cell_style,
                    )
                    for cell in row
                ]
                for r_idx, row in enumerate(norm_rows)
            ]
            tbl = Table(tbl_data, colWidths=col_widths, repeatRows=1)
            tbl_cmds = [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#334155")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
            for r_idx in range(1, len(tbl_data)):
                bg = colors.HexColor("#F8FAFC") if r_idx % 2 == 1 else colors.white
                tbl_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), bg))
            tbl.setStyle(TableStyle(tbl_cmds))
            story.append(tbl)
            story.append(Spacer(1, 10))
            continue

        # Bullet list item
        if re.match(r"^\s*[-*]\s+", line):
            indent_spaces = len(line) - len(line.lstrip())
            item_text = re.sub(r"^\s*[-*]\s+", "", line).strip()
            i += 1
            while (
                i < len(raw_lines)
                and raw_lines[i].strip()
                and not re.match(r"^\s*[-*#>\d`]", raw_lines[i].strip())
                and "|" not in raw_lines[i]
            ):
                item_text += " " + raw_lines[i].strip()
                i += 1
            style = (
                ParagraphStyle(
                    "NestedList",
                    parent=list_style,
                    leftIndent=34,
                )
                if indent_spaces >= 2
                else list_style
            )
            story.append(Paragraph(f"•  {_format_inline(item_text)}", style))
            continue

        # Numbered list item
        num_m = re.match(r"^\s*(\d+)\.\s+(.*)$", line)
        if num_m:
            num_label = num_m.group(1)
            item_text = num_m.group(2).strip()
            i += 1
            while (
                i < len(raw_lines)
                and raw_lines[i].strip()
                and not re.match(r"^\s*[-*#>\d`]", raw_lines[i].strip())
                and "|" not in raw_lines[i]
            ):
                item_text += " " + raw_lines[i].strip()
                i += 1
            story.append(Paragraph(f"<b>{num_label}.</b>  {_format_inline(item_text)}", list_style))
            continue

        # Regular paragraph
        para_lines = [stripped]
        i += 1
        while (
            i < len(raw_lines)
            and raw_lines[i].strip()
            and not raw_lines[i].strip().startswith(("#", ">", "```", "---", "-", "*"))
            and not re.match(r"^\d+\.\s+", raw_lines[i].strip())
            and "|" not in raw_lines[i]
        ):
            para_lines.append(raw_lines[i].strip())
            i += 1
        story.append(Paragraph(_format_inline(" ".join(para_lines)), body_style))

    while story and isinstance(story[-1], Spacer):
        story.pop()

    footer_fn = _make_footer(doc_title)
    doc.build(story, onFirstPage=footer_fn, onLaterPages=footer_fn)


def main() -> None:
    # 1. Regenerate large-print HOW-TO-USE.pdf + enlarged figures
    generate_how_to_use_pdf.main()

    # 2. Generate large-print PDFs for every other root .md file
    for md_name, title in TARGET_MD_FILES:
        md_path = REPO_ROOT / md_name
        pdf_path = REPO_ROOT / md_name.replace(".md", ".pdf")
        render_markdown_to_large_pdf(md_path, pdf_path, title)
        print(f"Generated Large-Print PDF: {pdf_path} ({pdf_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
