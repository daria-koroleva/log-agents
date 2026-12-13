# Builds detailed_report.docx from DETAILED_REPORT.md + report-assets PNGs.

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SRC = HERE / "DETAILED_REPORT.md"
OUT = HERE / "detailed_report.docx"


def set_run_font(run, size=11, bold=False, italic=False, code=False, color=None):
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = "Consolas" if code else "Calibri"
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), "Consolas" if code else "Calibri")
    rFonts.set(qn("w:hAnsi"), "Consolas" if code else "Calibri")
    if color is not None:
        run.font.color.rgb = color


def add_rich_runs(paragraph, text: str, size: int = 11):
    parts = re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, size=size, bold=True)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, size=size - 1, code=True, color=RGBColor(40, 40, 120))
        else:
            run = paragraph.add_run(part)
            set_run_font(run, size=size)


def add_code_block(doc: Document, lines: list[str]):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run("\n".join(lines))
    set_run_font(run, size=9, code=True)
    # Light gray shading
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F3F3F6")
    shd.set(qn("w:val"), "clear")
    pPr = p._p.get_or_add_pPr()
    pPr.append(shd)


def add_table(doc: Document, rows: list[list[str]]):
    if not rows:
        return
    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"
    for r_idx, row in enumerate(rows):
        for c_idx in range(cols):
            cell = table.rows[r_idx].cells[c_idx]
            cell.text = ""
            p = cell.paragraphs[0]
            val = row[c_idx] if c_idx < len(row) else ""
            add_rich_runs(p, val, size=10)
            if r_idx == 0:
                for run in p.runs:
                    run.bold = True
                # Blue header fill
                tc = cell._tc
                tcPr = tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd")
                shd.set(qn("w:fill"), "235A96")
                shd.set(qn("w:val"), "clear")
                tcPr.append(shd)
                for run in p.runs:
                    run.font.color.rgb = RGBColor(255, 255, 255)
    doc.add_paragraph()


def parse_and_build(md: str) -> Document:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.strip() == "---":
            i += 1
            continue
        if line.startswith("# "):
            p = doc.add_heading(line[2:].strip(), level=0)
            for run in p.runs:
                set_run_font(run, size=22, bold=True)
            i += 1
            continue
        if line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=1)
            i += 1
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=2)
            i += 1
            continue
        if line.startswith("![") and "](" in line:
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line.strip())
            caption = ""
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("*Figure"):
                caption = lines[i + 1].strip().strip("*")
                i += 1
            if m:
                img = (HERE / m.group(2)).resolve()
                if img.exists():
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = p.add_run()
                    # Wide enough to copy cleanly in Word
                    run.add_picture(str(img), width=Inches(6.3))
                if caption:
                    cap = doc.add_paragraph()
                    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = cap.add_run(caption)
                    set_run_font(run, size=9, italic=True, color=RGBColor(70, 70, 70))
            i += 1
            continue
        if line.startswith("```"):
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            add_code_block(doc, code)
            continue
        if line.startswith("|"):
            table: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|"):
                row = lines[i].strip()
                inner = row.strip("|")
                if set(inner.replace("|", "").replace("-", "").replace(":", "").replace(" ", "")) == set():
                    i += 1
                    continue
                cells = [c.strip() for c in row.strip("|").split("|")]
                table.append(cells)
                i += 1
            add_table(doc, table)
            continue
        if line.startswith("- "):
            while i < len(lines) and lines[i].startswith("- "):
                p = doc.add_paragraph(style="List Bullet")
                add_rich_runs(p, lines[i][2:].strip())
                i += 1
            continue
        if re.match(r"^\d+\.\s", line):
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i]):
                m = re.match(r"^(\d+)\.\s+(.*)$", lines[i])
                text = m.group(2).rstrip()
                i += 1
                extra = []
                while i < len(lines) and (
                    lines[i].startswith("   ")
                    or (lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^\d+\.\s", lines[i]))
                ):
                    if lines[i].strip():
                        extra.append(lines[i].strip())
                    i += 1
                if extra:
                    text = text + " — " + " ".join(extra)
                p = doc.add_paragraph(style="List Number")
                add_rich_runs(p, text)
            continue
        # paragraph / meta
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(
            ("#", "|", "-", "```", "![", "---")
        ) and not re.match(r"^\d+\.\s", lines[i]):
            # keep **Label:** lines as their own paragraphs
            if re.match(r"^\*\*[^*]+:\*\*", lines[i].strip()) and re.match(r"^\*\*[^*]+:\*\*", para[0]):
                break
            para.append(lines[i].strip())
            i += 1
        p = doc.add_paragraph()
        add_rich_runs(p, " ".join(para))
    return doc


def main():
    md = SRC.read_text(encoding="utf-8-sig")
    doc = parse_and_build(md)
    doc.save(str(OUT))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
