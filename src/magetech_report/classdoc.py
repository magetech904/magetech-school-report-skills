"""class-register-doc agent: Word class register per arm, generated from the master register."""
import logging
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import logo as lg
from . import style as st

log = logging.getLogger("magetech_report.classdoc")


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), st.rgb(hex_))
    tcPr.append(shd)


def build_class_register(cfg, class_name, arm, students, path, base="."):
    pri = st.rgb(cfg["colors"]["primary"])
    sec = st.rgb(cfg["colors"]["secondary"])
    doc = Document()
    sec_ = doc.sections[0]
    sec_.left_margin = sec_.right_margin = Cm(1.8)
    sec_.top_margin = sec_.bottom_margin = Cm(1.6)
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(10)

    # The logo is resolved from disk (config path, else any assets/logo.*) and a broken
    # picture must never block the register: fall back to no logo and keep going.
    try:
        logo = lg.resolve(base, cfg)
    except Exception:
        logo = None
    if logo is not None:
        try:
            lp = doc.add_paragraph(); lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            lp.add_run().add_picture(str(logo), width=Cm(2.8))
        except Exception as exc:
            log.warning("Skipping the school logo in the Word class register: %s", exc)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(cfg["school"]["name"]); r.bold = True; r.font.size = Pt(17); r.font.color.rgb = RGBColor.from_string(pri)
    for text, size, italic in ((f"“{cfg['school'].get('motto','')}”", 10, True), (cfg["school"]["address"], 9, False),
                               ("Tel: " + "  |  ".join(cfg["school"]["phones"]), 9, False)):
        q = doc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(0)
        rr = q.add_run(text); rr.italic = italic; rr.font.size = Pt(size)

    t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_before = Pt(10)
    rt = t.add_run(f"CLASS REGISTER: {class_name.upper()} {arm.upper()}"); rt.bold = True; rt.font.size = Pt(13); rt.font.color.rgb = RGBColor.from_string(pri)
    s = doc.add_paragraph(f"Session {cfg['academic']['session']}   |   Pupils: {len(students)}"); s.alignment = WD_ALIGN_PARAGRAPH.CENTER

    tbl = doc.add_table(rows=1, cols=3)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, (h, w) in zip(tbl.rows[0].cells, (("S/N", 1.6), ("STUDENT ID", 4.0), ("STUDENT NAME", 11.2))):
        c.width = Cm(w); _shade(c, pri)
        run = c.paragraphs[0].add_run(h); run.bold = True; run.font.size = Pt(9); run.font.color.rgb = RGBColor(255, 255, 255)
    for i, stu in enumerate(students, 1):
        row = tbl.add_row().cells
        for c, v, w in zip(row, (str(i), stu["id"], stu["name"]), (1.6, 4.0, 11.2)):
            c.width = Cm(w)
            c.paragraphs[0].add_run(v).font.size = Pt(10)
            if i % 2 == 0:
                _shade(c, st.tint(cfg["colors"]["primary"], 0.92))
        row[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    f = doc.add_paragraph(); f.paragraph_format.space_before = Pt(8)
    fr = f.add_run("Generated from Student_Register.xlsx. Edit the master register, not this document.")
    fr.italic = True; fr.font.size = Pt(8)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path
