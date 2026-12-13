# make_report_pdf.py - builds report_for_daria.pdf from REPORT_PARAGRAPH.md
from pathlib import Path

from fpdf import FPDF

HERE = Path(__file__).resolve().parent
SRC = HERE / "REPORT_PARAGRAPH.md"
OUT = HERE / "report_for_daria.pdf"


def main():
    text = SRC.read_text(encoding="utf-8-sig")
    title = "Report paragraph: Analyst and Reporter (for Daria)"
    body_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            continue
        if stripped == "---":
            continue
        body_lines.append(line)
    body = "\n".join(body_lines).strip()

    safe = (
        body.replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2026", "...")
        .replace("**", "")
        .replace("`", "")
    )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(0, 8, title)
    pdf.ln(4)
    pdf.set_font("Helvetica", size=11)
    for para in safe.split("\n\n"):
        para = " ".join(para.split())
        if not para:
            continue
        pdf.multi_cell(0, 6, para)
        pdf.ln(3)
    pdf.output(str(OUT))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
