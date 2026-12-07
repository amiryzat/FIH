"""Builds the submitted proposal from the version without a cover:
template cover in front (coloured banner, group name Phishr), the old "1. Cover details"
section removed and the sections renumbered, body text in Arial 11 and justified.

Source: backups/CSC566_Fish_Freshness_Proposal_Revised_no_cover.docx
Output: proposal/CSC566_Fish_Freshness_Proposal_Revised.docx and .pdf
Run:  .venv/bin/python report/add_cover_to_proposal.py
"""
import re
import subprocess
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

from cover import add_cover

ROOT = Path(__file__).resolve().parents[1]
doc = docx.Document(str(ROOT / "backups" / "CSC566_Fish_Freshness_Proposal_Revised_no_cover.docx"))
body = doc.element.body


def arial(rpr_owner):
    rf = rpr_owner.get_or_add_rPr().get_or_add_rFonts()
    for k in list(rf.attrib):
        if "Theme" in k:
            del rf.attrib[k]
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(k), "Arial")


# 1. drop the "1. Cover details" section (heading and everything up to "2. Problem statement")
paras = doc.paragraphs
start = next(p for p in paras if p.text.strip() == "1. Cover details")._p
end = next(p for p in paras if p.text.strip() == "2. Problem statement")._p
el = start
while el is not end:
    nxt = el.getnext()
    body.remove(el)
    el = nxt

# 2. renumber the section headings 2 to 8 as 1 to 7
for p in doc.paragraphs:
    m = re.match(r"^(\d+)\. ", p.text)
    if p.style.name.startswith("Heading") and m:
        n = int(m.group(1))
        first = next(r for r in p.runs if r.text)
        first.text = first.text.replace(f"{n}.", f"{n - 1}.", 1)

# 3. Arial 11, justified body text (centred paragraphs such as figures and captions stay centred)
for name in ("Normal", "List Paragraph"):
    st = doc.styles[name]
    st.font.name, st.font.size = "Arial", Pt(11)
    arial(st.element)
for name in ("Heading 1", "Heading 2", "Heading 3"):
    st = doc.styles[name]
    st.font.name = "Arial"
    arial(st.element)
for p in doc.paragraphs:
    for r in p.runs:
        r.font.name = "Arial"
        arial(r._r)
        if not p.style.name.startswith("Heading"):
            r.font.size = Pt(11)
    if not p.style.name.startswith("Heading") and p.alignment != WD_ALIGN_PARAGRAPH.CENTER:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
for t in doc.tables:
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for r in p.runs:
                    r.font.name = "Arial"
                    arial(r._r)

# 4. cover
add_cover(doc, doc.paragraphs[0], "A Project Proposal Submitted in Fulfillment of the Requirements for "
                                  "CSC566 Image Processing", "6TH DECEMBER 2026")
out = ROOT / "proposal" / "CSC566_Fish_Freshness_Proposal_Revised.docx"
doc.save(out)
subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out.parent), str(out)],
               check=True, capture_output=True)
print("saved", out)
