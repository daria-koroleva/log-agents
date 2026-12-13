# Builds detailed_report.pdf from DETAILED_REPORT.md + report-assets PNGs.
# Renders headings, tables, code fences, lists, figures, and bold spans.

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

HERE = Path(__file__).resolve().parent
SRC = HERE / "DETAILED_REPORT.md"
OUT = HERE / "detailed_report.pdf"

# Prefer a Windows Unicode font so arrows and middots survive.
FONT_CANDIDATES = [
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path(r"C:\Windows\Fonts\calibri.ttf"),
    Path(r"C:\Windows\Fonts\segoeui.ttf"),
]


def ascii_safe(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2248": "~",
        "\u2192": "->",
        "\u00b7": " - ",
        "→": "->",
        "·": " - ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def strip_md(text: str) -> str:
    text = ascii_safe(text)
    text = text.replace("**", "").replace("`", "")
    return text


class ReportPDF(FPDF):
    def __init__(self):
        super().__init__(format="Letter", unit="mm")
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(16, 14, 16)
        self._unicode = False
        for path in FONT_CANDIDATES:
            if path.exists():
                self.add_font("Body", "", str(path))
                # Bold variant if present
                bold = path.with_name(path.stem + "bd.ttf")
                if not bold.exists():
                    bold = path.with_name(path.stem + "b.ttf")
                if bold.exists():
                    self.add_font("Body", "B", str(bold))
                else:
                    self.add_font("Body", "B", str(path))
                italic = path.with_name(path.stem + "i.ttf")
                if italic.exists():
                    self.add_font("Body", "I", str(italic))
                else:
                    self.add_font("Body", "I", str(path))
                self._unicode = True
                break

    def footer(self):
        self.set_y(-14)
        self._set_font("", 8)
        self.set_text_color(100, 100, 100)
        self.cell(0, 8, f"Agents flow report (Aryan)  |  page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)

    def _set_font(self, style: str = "", size: int = 11):
        if self._unicode:
            self.set_font("Body", style, size)
        else:
            family = "Helvetica"
            self.set_font(family, style, size)

    def _content_bottom(self) -> float:
        return self.h - 16

    def _ensure_space(self, needed: float):
        """Move to a new page if the next block will not fully fit (no orphan tails)."""
        if self.get_y() + needed > self._content_bottom() and needed < self.h - 50:
            self.add_page()

    def write_rich(self, text: str, size: int = 11, line_h: float = 5.5):
        """Write a paragraph with **bold** and `code` spans."""
        text = ascii_safe(text)
        self._set_font("", size)
        # Keep short paragraphs together instead of leaving one line on the next page
        plain = strip_md(text)
        est_lines = self.multi_cell(self.epw, line_h, plain, dry_run=True, output="LINES")
        needed = line_h * max(1, len(est_lines)) + 2
        if len(est_lines) <= 4:
            self._ensure_space(needed)
        # Split on **bold** or `code`
        parts = re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text)
        for part in parts:
            if not part:
                continue
            if part.startswith("**") and part.endswith("**"):
                self._set_font("B", size)
                self.write(line_h, part[2:-2])
                self._set_font("", size)
            elif part.startswith("`") and part.endswith("`"):
                self._set_font("", size - 1)
                self.set_text_color(40, 40, 120)
                self.write(line_h, part[1:-1])
                self.set_text_color(0, 0, 0)
                self._set_font("", size)
            else:
                self.write(line_h, part)
        self.ln(line_h)

    def heading(self, text: str, level: int):
        sizes = {1: 18, 2: 14, 3: 12}
        gaps = {1: 3, 2: 5, 3: 3}
        # Keep section titles with the content that follows (avoid orphan headings)
        min_room = {1: 40, 2: 70, 3: 55}.get(level, 30)
        if self.get_y() + min_room > self._content_bottom():
            self.add_page()
        else:
            self.ln(gaps.get(level, 3))
        self._set_font("B", sizes.get(level, 12))
        self.multi_cell(self.epw, sizes.get(level, 12) * 0.5, strip_md(text))
        if level == 1:
            y = self.get_y()
            self.set_draw_color(40, 90, 160)
            self.set_line_width(0.6)
            self.line(self.l_margin, y + 1, self.l_margin + self.epw, y + 1)
            self.set_draw_color(0, 0, 0)
            self.ln(3)
        else:
            self.ln(2)
        self._set_font("", 11)

    def paragraph(self, text: str):
        self.write_rich(text, size=11, line_h=5.2)

    def bullet(self, text: str):
        x = self.l_margin
        self.set_x(x)
        self._set_font("", 11)
        self.cell(6, 5.5, "-")
        self.set_x(x + 6)
        # write_rich ends with ln; keep indent for wrap by using multi_cell on stripped text with bold handled simply
        self._write_indented_rich(text, indent=x + 6)

    def numbered(self, num: str, text: str):
        x = self.l_margin
        self.set_x(x)
        self._set_font("B", 11)
        self.cell(8, 5.5, f"{num}.")
        self._set_font("", 11)
        self.set_x(x + 8)
        self._write_indented_rich(text, indent=x + 8)

    def _write_indented_rich(self, text: str, indent: float):
        text = ascii_safe(text)
        # Flatten bold/code for wrapped multi_cell to avoid write() indent issues
        plain = strip_md(text)
        width = self.w - self.r_margin - indent
        self.set_x(indent)
        self.multi_cell(width, 5.5, plain)
        self.ln(1)

    def meta_line(self, text: str):
        self._set_font("", 10)
        self.set_text_color(60, 60, 60)
        self.write_rich(text, size=10, line_h=5)
        self.set_text_color(0, 0, 0)

    def figure(self, path: Path, caption: str):
        if not path.exists():
            return
        # Keep figure + caption together; start a new page if needed
        caption_h = 10
        max_img_h = min(100, self._content_bottom() - self.get_y() - 12 - caption_h)
        if max_img_h < 55:
            self.add_page()
            max_img_h = 100
        self.ln(2)
        # Scale by width, but also cap height so the caption stays on this page
        from PIL import Image as PILImage

        with PILImage.open(path) as im:
            iw, ih = im.size
        draw_w = self.epw
        draw_h = draw_w * (ih / iw)
        if draw_h > max_img_h:
            draw_h = max_img_h
            draw_w = draw_h * (iw / ih)
        self.image(str(path), w=draw_w, h=draw_h)
        self.set_x(self.l_margin)
        self.ln(2)
        if caption:
            self._set_font("I", 9)
            self.set_text_color(70, 70, 70)
            self.multi_cell(self.epw, 4.5, strip_md(caption.lstrip("*").rstrip("*")))
            self.set_text_color(0, 0, 0)
            self._set_font("", 11)
        self.ln(2)

    def code_block(self, lines: list[str]):
        body = "\n".join(lines)
        body = ascii_safe(body)
        self.ln(1)
        # Estimate height
        line_h = 4.2
        box_h = max(12, len(lines) * line_h + 6)
        if self.get_y() + box_h > self._content_bottom():
            self.add_page()
        x = self.l_margin
        y = self.get_y()
        self.set_fill_color(245, 245, 248)
        self.set_draw_color(210, 210, 220)
        self.rect(x, y, self.epw, box_h, style="DF")
        self.set_xy(x + 3, y + 3)
        self.set_font("Courier", size=8)
        for raw in lines:
            self.set_x(x + 3)
            self.cell(self.epw - 6, line_h, ascii_safe(raw)[:95], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_y(y + box_h + 2)
        self._set_font("", 11)
        self.set_draw_color(0, 0, 0)

    def table(self, rows: list[list[str]]):
        if not rows:
            return
        self.ln(2)
        cols = max(len(r) for r in rows)
        # Normalize row widths
        norm = [r + [""] * (cols - len(r)) for r in rows]
        # Column weights: first column a bit wider when 2-3 cols
        if cols == 2:
            weights = [0.35, 0.65]
        elif cols == 3:
            weights = [0.22, 0.22, 0.56]
        else:
            weights = [1 / cols] * cols
        widths = [self.epw * w for w in weights]

        def row_height(cells: list[str], header: bool) -> float:
            self._set_font("B" if header else "", 9 if header else 9)
            h = 6
            for i, cell in enumerate(cells):
                lines = self.multi_cell(widths[i], 4.5, strip_md(cell), dry_run=True, output="LINES")
                h = max(h, 4.5 * max(1, len(lines)) + 2)
            return h

        def draw_row(cells: list[str], header: bool, zebra: int):
            h = row_height(cells, header)
            if self.get_y() + h > self._content_bottom():
                self.add_page()
                if not header and norm:
                    # repeat header after a page break
                    draw_row(norm[0], True, 0)
                    h = row_height(cells, False)
            x0 = self.l_margin
            y0 = self.get_y()
            if header:
                self.set_fill_color(35, 90, 150)
                self.set_text_color(255, 255, 255)
                self._set_font("B", 9)
            else:
                if zebra % 2 == 0:
                    self.set_fill_color(248, 248, 252)
                else:
                    self.set_fill_color(255, 255, 255)
                self.set_text_color(0, 0, 0)
                self._set_font("", 9)
            x = x0
            for i, cell in enumerate(cells):
                self.set_xy(x, y0)
                self.rect(x, y0, widths[i], h, style="DF")
                self.set_xy(x + 1.5, y0 + 1)
                self.multi_cell(widths[i] - 3, 4.5, strip_md(cell), border=0)
                x += widths[i]
            self.set_y(y0 + h)
            self.set_text_color(0, 0, 0)

        # Prefer keeping small tables on one page
        est = sum(row_height(r, i == 0) for i, r in enumerate(norm))
        if est < 90 and self.get_y() + est > self._content_bottom():
            self.add_page()

        for r_idx, cells in enumerate(norm):
            draw_row(cells, r_idx == 0, r_idx)
        self.ln(1.5)
        self._set_font("", 11)


def parse_blocks(md: str) -> list[tuple]:
    """Return a list of ('heading'|'para'|'table'|'code'|'image'|'list'|'meta'|'hr', payload)."""
    lines = md.splitlines()
    blocks: list[tuple] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.strip() == "---":
            blocks.append(("hr", None))
            i += 1
            continue
        if line.startswith("# "):
            blocks.append(("heading", (1, line[2:].strip())))
            i += 1
            continue
        if line.startswith("## "):
            blocks.append(("heading", (2, line[3:].strip())))
            i += 1
            continue
        if line.startswith("### "):
            blocks.append(("heading", (3, line[4:].strip())))
            i += 1
            continue
        if line.startswith("![") and "](" in line:
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line.strip())
            caption = ""
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("*Figure"):
                caption = lines[i + 1].strip()
                i += 1
            if m:
                blocks.append(("image", (m.group(2), caption or m.group(1))))
            i += 1
            continue
        if line.startswith("```"):
            lang = line.strip()[3:]
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1  # closing fence
            blocks.append(("code", code))
            continue
        if line.startswith("|"):
            table: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|"):
                row = lines[i].strip()
                # skip separator
                inner = row.strip("|")
                if set(inner.replace("|", "").replace("-", "").replace(":", "").replace(" ", "")) == set():
                    i += 1
                    continue
                cells = [c.strip() for c in row.strip("|").split("|")]
                table.append(cells)
                i += 1
            blocks.append(("table", table))
            continue
        if line.startswith("- "):
            items: list[str] = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(lines[i][2:].strip())
                i += 1
            blocks.append(("list", items))
            continue
        if re.match(r"^\d+\.\s", line):
            items: list[tuple[str, str]] = []
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i]):
                m = re.match(r"^(\d+)\.\s+(.*)$", lines[i])
                num, first = m.group(1), m.group(2).rstrip()
                i += 1
                extra = []
                while i < len(lines) and (
                    lines[i].startswith("   ")
                    or (lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^\d+\.\s", lines[i]))
                ):
                    if lines[i].strip():
                        extra.append(lines[i].strip())
                    i += 1
                text = first
                if extra:
                    text = first + " — " + " ".join(extra)
                items.append((num, text))
            blocks.append(("numbered", items))
            continue
        # One metadata / short line starting with **Label:**
        stripped = line.strip()
        if re.match(r"^\*\*[^*]+:\*\*", stripped):
            blocks.append(("meta", stripped.rstrip()))
            i += 1
            continue
        # paragraph: gather until blank (do not merge meta-style lines)
        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(
            ("#", "|", "-", "```", "![", "---")
        ) and not re.match(r"^\d+\.\s", lines[i]) and not re.match(r"^\*\*[^*]+:\*\*", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        blocks.append(("para", " ".join(para)))
    return blocks


def main():
    md = SRC.read_text(encoding="utf-8-sig")
    pdf = ReportPDF()
    pdf.add_page()
    blocks = parse_blocks(md)

    for idx, (kind, payload) in enumerate(blocks):
        if kind == "heading":
            level, text = payload
            # Keep heading with a following small table / code block
            extra = 0
            nxt = blocks[idx + 1] if idx + 1 < len(blocks) else None
            if nxt and nxt[0] == "table":
                extra = 10 + 7 * len(nxt[1])
            elif nxt and nxt[0] == "code":
                extra = 10 + 4.2 * len(nxt[1])
            elif nxt and nxt[0] in ("list", "numbered"):
                extra = 8 + 6 * len(nxt[1])
            if extra:
                min_room = {1: 40, 2: 55, 3: 30}.get(level, 30) + extra
                if pdf.get_y() + min_room > pdf._content_bottom():
                    pdf.add_page()
            pdf.heading(text, level)
        elif kind == "meta":
            pdf.meta_line(payload)
        elif kind == "para":
            pdf.paragraph(payload)
        elif kind == "list":
            for item in payload:
                pdf.bullet(item)
            pdf.ln(1)
        elif kind == "numbered":
            for num, text in payload:
                pdf.numbered(num, text)
            pdf.ln(1)
        elif kind == "table":
            pdf.table(payload)
        elif kind == "code":
            pdf.code_block(payload)
        elif kind == "image":
            rel, caption = payload
            pdf.figure((HERE / rel).resolve(), caption)
        elif kind == "hr":
            pdf.ln(2)
            y = pdf.get_y()
            pdf.set_draw_color(200, 200, 200)
            pdf.line(pdf.l_margin, y, pdf.l_margin + pdf.epw, y)
            pdf.set_draw_color(0, 0, 0)
            pdf.ln(3)

    pdf.output(str(OUT))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
