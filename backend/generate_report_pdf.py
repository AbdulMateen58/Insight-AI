import os
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas for dynamic total page count."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        # Top banner line
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(40, 755, 572, 755)

        # Header Text
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawString(40, 762, "InsightAI — Complete Technical Architecture & Viva Defense Report")

        # Footer line
        self.line(40, 45, 572, 45)

        # Footer Text
        self.setFont("Helvetica", 8)
        self.drawString(40, 32, "CONFIDENTIAL & PROPRIETARY — PREPARED FOR FINAL PROJECT EVALUATION")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(572, 32, page_str)
        self.restoreState()


def clean_md_inline(text: str) -> str:
    """Escapes XML and cleans inline markdown formatting for ReportLab Paragraphs."""
    t = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Bold: **text** -> <b>text</b>
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    # Italic: *text* -> <i>\1</i>
    t = re.sub(r"\*(.+?)\*", r"<i>\1</i>", t)
    # Inline code: `text` -> <font name="Courier" color="#1e293b"><b>\1</b></font>
    t = re.sub(r"`(.+?)`", r'<font name="Courier" color="#1e293b"><b>\1</b></font>', t)
    return t


def build_pdf_from_markdown(md_path: Path, pdf_path: Path):
    print(f"Reading markdown from: {md_path}")
    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=55,
        bottomMargin=55,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=8,
    )

    subtitle_style = ParagraphStyle(
        "CoverSubTitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )

    h1_style = ParagraphStyle(
        "Heading1_Custom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=5,
        keepWithNext=True,
    )

    h2_style = ParagraphStyle(
        "Heading2_Custom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#334155"),
        spaceBefore=9,
        spaceAfter=3,
        keepWithNext=True,
    )

    h3_style = ParagraphStyle(
        "Heading3_Custom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceBefore=7,
        spaceAfter=2,
        keepWithNext=True,
    )

    body_style = ParagraphStyle(
        "Body_Custom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )

    bullet_style = ParagraphStyle(
        "Bullet_Custom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#1e293b"),
        leftIndent=12,
        spaceAfter=2.5,
    )

    code_style = ParagraphStyle(
        "Code_Custom",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=7.0,
        leading=9.0,
        textColor=colors.HexColor("#0f172a"),
        leftIndent=10,
        spaceAfter=1,
    )

    th_style = ParagraphStyle(
        "TH_Custom",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.0,
        leading=8.5,
        textColor=colors.white,
    )

    td_style = ParagraphStyle(
        "TD_Custom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=6.5,
        leading=8.0,
        textColor=colors.HexColor("#1e293b"),
    )

    flowables = []

    # Title header banner
    flowables.append(Paragraph("InsightAI — AI-Powered Autonomous Data Analyst", title_style))
    flowables.append(Paragraph("Complete Technical Architecture Report, Engineering Specification & Technical Interview Preparation Guide", subtitle_style))
    flowables.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4f46e5"), spaceAfter=10))

    in_code_block = False
    in_table = False
    table_rows = []

    for line in lines:
        stripped = line.strip()

        # Handle Code Fences
        if stripped.startswith("```"):
            if in_code_block:
                in_code_block = False
                flowables.append(Spacer(1, 4))
            else:
                in_code_block = True
                flowables.append(Spacer(1, 3))
            continue

        if in_code_block:
            # Emit each line of code as a separate small Paragraph so it can paginate cleanly across pages!
            c_text = clean_md_inline(line.rstrip("\n"))
            if not c_text:
                flowables.append(Spacer(1, 4))
            else:
                flowables.append(Paragraph(f'<font color="#334155">{c_text}</font>', code_style))
            continue

        # Handle Markdown Tables
        if "|" in stripped and not stripped.startswith(">"):
            parts = [p.strip() for p in stripped.split("|")[1:-1]]
            if len(parts) >= 2:
                # Check if separator row
                if all(re.match(r"^:?-+:?$", p) for p in parts):
                    continue
                if not in_table:
                    in_table = True
                    table_rows = []
                table_rows.append(parts)
                continue
        else:
            if in_table:
                # Render table
                if len(table_rows) > 0:
                    num_cols = len(table_rows[0])
                    col_width = 532.0 / num_cols
                    col_widths = [col_width] * num_cols

                    formatted_data = []
                    for row_idx, row in enumerate(table_rows):
                        row_cells = []
                        for cell in row:
                            st = th_style if row_idx == 0 else td_style
                            clean_cell = clean_md_inline(cell)
                            row_cells.append(Paragraph(clean_cell, st))
                        # Pad row if uneven
                        while len(row_cells) < num_cols:
                            row_cells.append(Paragraph("", td_style))
                        formatted_data.append(row_cells[:num_cols])

                    t = Table(formatted_data, colWidths=col_widths, repeatRows=1)
                    t.setStyle(TableStyle([
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 3),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ]))
                    flowables.append(t)
                    flowables.append(Spacer(1, 5))
                in_table = False
                table_rows = []

        if not stripped:
            continue

        # Horizontal rule
        if stripped in ("---", "***", "___"):
            flowables.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e2e8f0"), spaceAfter=6, spaceBefore=4))
            continue

        # Headings
        if stripped.startswith("# "):
            h_text = clean_md_inline(stripped[2:])
            flowables.append(Paragraph(h_text, h1_style))
            continue
        elif stripped.startswith("## "):
            h_text = clean_md_inline(stripped[3:])
            flowables.append(Paragraph(h_text, h1_style))
            continue
        elif stripped.startswith("### "):
            h_text = clean_md_inline(stripped[4:])
            flowables.append(Paragraph(h_text, h2_style))
            continue
        elif stripped.startswith("#### "):
            h_text = clean_md_inline(stripped[5:])
            flowables.append(Paragraph(h_text, h3_style))
            continue

        # Blockquote / Callout
        if stripped.startswith("> "):
            bq_text = clean_md_inline(stripped[2:])
            p = Paragraph(f"<i>{bq_text}</i>", body_style)
            t = Table([[p]], colWidths=[532])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("LINEBEFORE", (0, 0), (0, -1), 2.5, colors.HexColor("#6366f1")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            flowables.append(t)
            flowables.append(Spacer(1, 3))
            continue

        # Bullet List
        if stripped.startswith("- ") or stripped.startswith("* "):
            bullet_text = clean_md_inline(stripped[2:])
            flowables.append(Paragraph(f"&bull; {bullet_text}", bullet_style))
            continue

        # Numbered List
        m_num = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m_num:
            num = m_num.group(1)
            item_text = clean_md_inline(m_num.group(2))
            flowables.append(Paragraph(f"<b>{num}.</b> {item_text}", bullet_style))
            continue

        # Standard Body Paragraph
        p_text = clean_md_inline(stripped)
        flowables.append(Paragraph(p_text, body_style))

    print(f"Building PDF with {len(flowables)} flowable elements...")
    doc.build(flowables, canvasmaker=NumberedCanvas)
    print(f"PDF successfully generated at: {pdf_path}")
    print(f"File size: {os.path.getsize(pdf_path):,} bytes")


if __name__ == "__main__":
    base_dir = Path(r"d:\Final Year Project")
    md = base_dir / "docs" / "INSIGHTAI_COMPLETE_TECHNICAL_REPORT.md"
    pdf = base_dir / "docs" / "INSIGHTAI_COMPLETE_TECHNICAL_REPORT.pdf"
    build_pdf_from_markdown(md, pdf)

