#!/usr/bin/env python3
"""docs 폴더의 .md 파일을 .docx로 변환하는 간단한 컨버터.

지원: 제목(#~####), 인용(>), 글머리/체크박스, 표(|...|), 코드블록(```),
일반 문단. 한글 폰트(맑은 고딕) 지정.
"""
import os
import re
import glob
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH

DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
KFONT = "맑은 고딕"


def set_korean_font(run, size=None, bold=None, mono=False, color=None):
    font = run.font
    name = "Consolas" if mono else KFONT
    font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), KFONT)
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if color is not None:
        font.color.rgb = RGBColor(*color)


def add_runs_with_bold(paragraph, text, base_size=11):
    """**bold** / `code` 인라인 처리."""
    # 토큰 분리: **...**, `...`
    pattern = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos:m.start()])
            set_korean_font(r, size=base_size)
        tok = m.group(0)
        if tok.startswith("**"):
            r = paragraph.add_run(tok[2:-2])
            set_korean_font(r, size=base_size, bold=True)
        else:  # `code`
            r = paragraph.add_run(tok[1:-1])
            set_korean_font(r, size=base_size, mono=True, color=(0xB0, 0x30, 0x60))
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        set_korean_font(r, size=base_size)


def split_table_row(line):
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def is_table_separator(line):
    return bool(re.match(r"^\s*\|?\s*:?-{2,}.*$", line)) and set(line.strip()) <= set("|-: ")


def convert(md_path, docx_path):
    with open(md_path, encoding="utf-8") as f:
        lines = f.read().split("\n")

    doc = Document()
    # 기본 스타일 폰트
    normal = doc.styles["Normal"]
    normal.font.name = KFONT
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), KFONT)

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        # 코드블록
        if line.strip().startswith("```"):
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # 닫는 ```
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(12)
            shade_paragraph(p)
            run = p.add_run("\n".join(code_lines) if code_lines else " ")
            set_korean_font(run, size=9.5, mono=True)
            continue

        # 표
        if "|" in line and line.strip().startswith("|") and i + 1 < n and is_table_separator(lines[i + 1]):
            header = split_table_row(line)
            i += 2  # 헤더 + 구분선
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_table_row(lines[i]))
                i += 1
            ncol = len(header)
            table = doc.add_table(rows=1, cols=ncol)
            table.style = "Light Grid Accent 1"
            hdr = table.rows[0].cells
            for c, txt in enumerate(header):
                if c < ncol:
                    hdr[c].text = ""
                    add_runs_with_bold(hdr[c].paragraphs[0], txt, base_size=10)
                    for r in hdr[c].paragraphs[0].runs:
                        r.font.bold = True
            for row in rows:
                cells = table.add_row().cells
                for c in range(ncol):
                    val = row[c] if c < len(row) else ""
                    cells[c].text = ""
                    add_runs_with_bold(cells[c].paragraphs[0], val, base_size=10)
            doc.add_paragraph()
            continue

        stripped = line.strip()

        # 빈 줄
        if stripped == "":
            i += 1
            continue

        # 수평선
        if stripped in ("---", "***", "___"):
            i += 1
            continue

        # 제목
        h = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if h:
            level = len(h.group(1))
            text = h.group(2)
            p = doc.add_heading(level=min(level, 4))
            p.text = ""
            run = p.add_run(text)
            sizes = {1: 20, 2: 16, 3: 13, 4: 12}
            set_korean_font(run, size=sizes.get(level, 11), bold=True,
                            color=(0x1F, 0x49, 0x2E))
            i += 1
            continue

        # 인용
        if stripped.startswith(">"):
            text = stripped.lstrip(">").strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(12)
            add_runs_with_bold(p, text)
            for r in p.runs:
                r.font.italic = True
                r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            i += 1
            continue

        # 글머리/체크박스/번호
        bullet = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", line)
        if bullet:
            indent = len(bullet.group(1))
            content = bullet.group(3)
            checkbox = re.match(r"^\[([ xX])\]\s+(.*)$", content)
            style = "List Bullet" if bullet.group(2) in ("-", "*") else "List Number"
            p = doc.add_paragraph(style=style)
            if indent >= 2:
                p.paragraph_format.left_indent = Pt(24 + indent)
            if checkbox:
                mark = "☑ " if checkbox.group(1).lower() == "x" else "☐ "
                content = mark + checkbox.group(2)
            add_runs_with_bold(p, content)
            i += 1
            continue

        # 일반 문단
        p = doc.add_paragraph()
        add_runs_with_bold(p, stripped)
        i += 1

    doc.save(docx_path)
    return docx_path


def shade_paragraph(paragraph):
    """코드블록 배경 음영."""
    from docx.oxml import OxmlElement
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F2F2F2")
    pPr.append(shd)


def main():
    md_files = sorted(glob.glob(os.path.join(DOCS_DIR, "*.md")))
    for md in md_files:
        docx = md[:-3] + ".docx"
        convert(md, docx)
        print(f"변환 완료: {os.path.basename(md)} -> {os.path.basename(docx)}")


if __name__ == "__main__":
    main()
