"""Cover page in the layout of the group's previous report ("Final report template"),
with the template's coloured banner (purple course box, navy faculty bar). Used by the final report (build_docs.py) and the proposal (add_cover_to_proposal.py)."""
from pathlib import Path

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "report" / "figures" / "uitm_logo.png"
TITLE = "Eye-Based Freshness Grading of Rastrelliger Mackerel Using Colour and Texture Features"
MEMBERS = [("MOHAMAD AMIR IZZAT BIN ROSDI", "2025394889"),
           ("MUHAMMAD ADLI FADHLAN BIN AZAME", "2025180775"),
           ("MUHAMMAD IZZUDDIN BIN IZAD EMI", "2025181293")]
GROUP = "6B"
GROUP_NAME = "PHISHR"
LECTURER = "TS. DR. ZAABA BIN AHMAD"


def _run(p, text, bold=False, size=12, white=False, font="Times New Roman"):
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.name = font
    r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), font)
    if white:
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    return r


def _shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(tcPr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto",
                                               qn("w:fill"): fill}))


def _borders(tbl, val="single"):
    tblPr = tbl._tbl.tblPr
    b = tblPr.makeelement(qn("w:tblBorders"), {})
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b.append(b.makeelement(qn(f"w:{side}"), {qn("w:val"): val, qn("w:sz"): "4", qn("w:space"): "0",
                                                 qn("w:color"): "000000"}))
    tblPr.append(b)


def _fixed_widths(tbl, widths):
    tbl.autofit = False
    tbl._tbl.tblPr.append(tbl._tbl.tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"}))
    for col, w in zip(tbl.columns, widths):
        col.width = Inches(w)
    for row in tbl.rows:
        for c, w in zip(row.cells, widths):
            c.width = Inches(w)


def add_cover(doc, anchor, subtitle, date, page_break=True):
    """Insert the cover before paragraph `anchor`, optionally ending with a page break."""
    def para(text="", bold=False, size=12, after=6):
        p = anchor.insert_paragraph_before("")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(after)
        if text:
            _run(p, text, bold=bold, size=size)
        return p

    def place(tbl):
        anchor._p.addprevious(tbl._tbl)

    # header band: logo | course code (purple) | faculty (navy), colours as in the template
    band = doc.add_table(rows=1, cols=3)
    _borders(band, val="nil")
    _fixed_widths(band, (2.0, 0.9, 3.6))
    logo, code, fac = band.rows[0].cells
    logo.paragraphs[0].add_run().add_picture(str(LOGO), width=Inches(1.75))
    for c, text, fill, white in ((code, "CSC566", "B0A3C4", False),
                                 (fac, "FACULTY OF COMPUTER AND MATHEMATICAL SCIENCES", "000062", True)):
        _shade(c, fill)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraphs[0].paragraph_format.space_before = Pt(4)
        _run(c.paragraphs[0], text, bold=True, size=11, white=white, font="Arial")
        c.vertical_alignment = 1  # centre
    place(band)

    para(after=6)
    para("UNIVERSITI TEKNOLOGI MARA (UiTM), TAPAH", bold=True, size=16, after=4)
    para("CAMPUS, PERAK BRANCH", bold=True, size=16, after=20)
    para("BACHELOR IN COMPUTER SCIENCE (HONS.) (CDCS230)", bold=True, size=16, after=20)
    para("IMAGE PROCESSING (CSC566)", bold=True, size=16, after=30)
    para(TITLE, bold=True, size=16, after=8)
    para(subtitle, size=12, after=14)
    para(f"GROUP NAME: {GROUP_NAME}", bold=True, size=13, after=14)
    para("PREPARED BY:", bold=True, size=13, after=10)

    t = doc.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t)
    for c, h in zip(t.rows[0].cells, ("STUDENT NAME", "STUDENT ID", "GROUP")):
        _shade(c, "D0CECE")
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(c.paragraphs[0], h, bold=True)
    for name, sid in MEMBERS:
        for c, v in zip(t.add_row().cells, (name, sid, GROUP)):
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(5)
            _run(p, v)
    _fixed_widths(t, (3.6, 1.6, 0.9))
    place(t)

    para(after=14)
    para("PREPARED FOR:", bold=True, size=13, after=4)
    para(LECTURER, bold=True, size=13, after=20)
    para("SUBMISSION DATE:", bold=True, size=13, after=4)
    p = para(date, bold=True, size=13, after=0)
    if page_break:
        p.add_run().add_break(WD_BREAK.PAGE)
