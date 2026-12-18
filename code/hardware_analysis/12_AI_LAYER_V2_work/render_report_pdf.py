#!/usr/bin/env python3
"""Render OUT/report/AI_LAYER_V2_REPORT.md to OUT/report/AI_LAYER_V2_REPORT.pdf via reportlab."""
from __future__ import annotations

import html
import re
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Preformatted, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin")
OUT = ROOT / "12_AI_LAYER_V2_2026-11-22"


def md_to_html(line: str) -> str:
    s = html.escape(line)
    s = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return s


def main() -> None:
    md_path = OUT / "report" / "AI_LAYER_V2_REPORT.md"
    pdf_path = OUT / "report" / "AI_LAYER_V2_REPORT.pdf"
    lines = md_path.read_text(encoding="utf-8").splitlines()

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
    h3 = ParagraphStyle("H3", parent=styles["Heading3"], fontSize=10.5, spaceBefore=6, spaceAfter=3)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9.0, leading=12.0, spaceAfter=4)
    code_st = ParagraphStyle("Code", parent=styles["Code"], fontName="Courier", fontSize=7.5, leading=9.5)

    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    story = []

    i = 0
    in_code = False
    code_buf = []
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            if in_code:
                story.append(Preformatted("\n".join(code_buf), code_st))
                story.append(Spacer(1, 4))
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(ln)
            i += 1
            continue

        if ln.startswith("|") and i + 1 < len(lines) and lines[i + 1].lstrip().startswith("|---"):
            tbl_lines = [ln]
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                tbl_lines.append(lines[j])
                j += 1
            rows_raw = [[Paragraph(md_to_html(c.strip()), ParagraphStyle("TCell", fontSize=7.5, leading=9.5)) for c in r.strip("|").split("|")] for r in tbl_lines]
            ncols = max(len(r) for r in rows_raw)
            col_w = (7.3 * inch) / max(ncols, 1)
            t = Table(rows_raw, colWidths=[col_w] * ncols, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(t)
            story.append(Spacer(1, 6))
            i = j
            continue

        if ln.startswith("# "):
            story.append(Paragraph(md_to_html(ln[2:]), h1))
        elif ln.startswith("## "):
            story.append(Paragraph(md_to_html(ln[3:]), h2))
        elif ln.startswith("### "):
            story.append(Paragraph(md_to_html(ln[4:]), h3))
        elif ln.strip() == "":
            story.append(Spacer(1, 3))
        elif ln.lstrip().startswith("- "):
            story.append(Paragraph("• " + md_to_html(ln.lstrip()[2:]), body))
        else:
            story.append(Paragraph(md_to_html(ln), body))
        i += 1

    doc.build(story)
    print(f"[DONE] Rendered PDF: {pdf_path} ({pdf_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
