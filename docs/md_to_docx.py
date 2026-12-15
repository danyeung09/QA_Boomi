"""Converts the project's Markdown docs to .docx.

Handles the Markdown subset actually used in SETUP.md / USER_GUIDE.md:
headings, paragraphs (with **bold** / `code` inline spans), bullet and
numbered lists, fenced code blocks, and GitHub-style pipe tables.
Not a general-purpose Markdown parser - deliberately scoped to what these
two files use.
"""

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

CODE_FONT = "Consolas"
BODY_FONT = "Calibri"


def add_inline_runs(paragraph, text):
    """Adds text to a paragraph, honoring **bold** and `code` spans."""
    pos = 0
    pattern = re.compile(r"(\*\*(.+?)\*\*|`(.+?)`)")
    for match in pattern.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos : match.start()])
        if match.group(2) is not None:
            run = paragraph.add_run(match.group(2))
            run.bold = True
        else:
            run = paragraph.add_run(match.group(3))
            run.font.name = CODE_FONT
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0xAF, 0x1F, 0x5C)
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def set_cell_shading(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:fill"): hex_color})
    tc_pr.append(shd)


def add_table(doc, rows):
    header, *body = rows
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Light Grid Accent 1"
    for i, text in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        set_cell_shading(cell, "DCE6F1")
    for row in body:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            add_inline_runs(cells[i].paragraphs[0], text)


def parse_table_row(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def is_separator_row(line):
    return bool(re.match(r"^\s*\|?[\s:|-]+\|?\s*$", line)) and "-" in line


def convert(md_path: Path, docx_path: Path, title: str):
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10.5)

    for level, size, color in [(1, 22, "1F3864"), (2, 16, "1F3864"), (3, 13, "2E5395")]:
        style = doc.styles[f"Heading {level}"]
        style.font.name = BODY_FONT
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.bold = True

    title_par = doc.add_paragraph()
    title_run = title_par.add_run(title)
    title_run.bold = True
    title_run.font.size = Pt(26)
    title_run.font.color.rgb = RGBColor.from_string("1F3864")
    title_par.alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph()

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    n = len(lines)
    first_h1_skipped = False

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing fence
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            run = p.add_run("\n".join(code_lines))
            run.font.name = CODE_FONT
            run.font.size = Pt(9.5)
            p_pr = p._p.get_or_add_pPr()
            shd = p_pr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:fill"): "F2F2F2"})
            p_pr.append(shd)
            continue

        # Heading
        heading_match = re.match(r"^(#{1,3})\s+(.*)", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            text = heading_match.group(2).strip()
            if level == 1 and not first_h1_skipped:
                # first H1 duplicates the cover title; skip it
                first_h1_skipped = True
                i += 1
                continue
            doc.add_heading(text, level=level)
            i += 1
            continue

        # Table
        if stripped.startswith("|") and i + 1 < n and is_separator_row(lines[i + 1]):
            table_rows = [parse_table_row(stripped)]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                table_rows.append(parse_table_row(lines[i]))
                i += 1
            add_table(doc, table_rows)
            doc.add_paragraph()
            continue

        # Bullet list
        if re.match(r"^[-*]\s+", stripped):
            p = doc.add_paragraph(style="List Bullet")
            add_inline_runs(p, re.sub(r"^[-*]\s+", "", stripped))
            i += 1
            continue

        # Numbered list
        if re.match(r"^\d+\.\s+", stripped):
            p = doc.add_paragraph(style="List Number")
            add_inline_runs(p, re.sub(r"^\d+\.\s+", "", stripped))
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            i += 1
            continue

        # Regular paragraph
        p = doc.add_paragraph()
        add_inline_runs(p, stripped)
        i += 1

    doc.save(docx_path)
    print(f"Wrote {docx_path}")


if __name__ == "__main__":
    docs_dir = Path(__file__).resolve().parent
    convert(docs_dir / "SETUP.md", docs_dir / "QA Boomi - Setup Guide.docx", "QA Boomi — Setup Guide")
    convert(docs_dir / "USER_GUIDE.md", docs_dir / "QA Boomi - User Guide.docx", "QA Boomi — User Guide")
