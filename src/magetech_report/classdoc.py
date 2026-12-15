"""class-register-doc agent: Word class register.

One Word document per class, named after the class, with a section per arm inside it.
Each arm starts on a new page and keeps its own table (S/N, Student ID, Student Name, Class)
and its own Class Teacher / Head Teacher signature lines. Generated from the master register.
"""
import logging
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import logo as lg
from . import style as st

log = logging.getLogger("magetech_report.classdoc")

GREY = "595959"
MUTED = "8A94A3"
INK = "16212B"
CONTENT_CM = 17.3


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), st.rgb(hex_))
    tcPr.append(shd)


def _cell_bottom_border(cell, color="9AA5B4", sz="6"):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "0"); bottom.set(qn("w:color"), st.rgb(color))
    borders.append(bottom)


def _paragraph_bottom_border(paragraph, color, sz="12"):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "4"); bottom.set(qn("w:color"), st.rgb(color))
    pBdr.append(bottom)
    pPr.append(pBdr)


def _run(par, text, size=10, bold=False, italic=False, color=None):
    r = par.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size)
    r.font.name = "Arial"
    if color:
        r.font.color.rgb = RGBColor.from_string(st.rgb(color))
    return r


def _field(par, instr, fallback="1"):
    """Insert a Word field (PAGE / NUMPAGES) into a paragraph."""
    run = par.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText"); instr_el.set(qn("xml:space"), "preserve"); instr_el.text = f" {instr} "
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t"); txt.text = fallback
    fld3 = OxmlElement("w:fldChar"); fld3.set(qn("w:fldCharType"), "end")
    for el in (fld1, instr_el, fld2, txt, fld3):
        run._r.append(el)
    run.font.size = Pt(8)
    run.font.name = "Arial"
    run.font.color.rgb = RGBColor.from_string(st.rgb(MUTED))


def _setup_header_footer(doc, cfg, class_name):
    """Compact running header on continuation pages + page-number footer on every page."""
    school = cfg["school"]
    acad = cfg.get("academic", {})
    session = acad.get("session", "")
    term = f"Term {acad.get('term', '')}"
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin = Cm(1.5)
    sec.bottom_margin = Cm(1.5)
    try:
        sec.different_first_page_header_footer = True
    except Exception:  # pragma: no cover - old python-docx
        pass

    # header on pages 2+ (page 1 carries the full letterhead in the body)
    hp = sec.header.paragraphs[0]
    hp.text = ""
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_CM), WD_TAB_ALIGNMENT.RIGHT)
    _run(hp, f"{school.get('name', '')}  ·  {class_name} Class Register", 8.5, bold=True, color=INK)
    hp.add_run("\t")
    _run(hp, f"Session {session}  ·  {term}", 8.5, color=GREY)

    # footers on every page
    for footer in (sec.footer, sec.first_page_footer):
        p = footer.paragraphs[0]
        p.text = ""
        p.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_CM), WD_TAB_ALIGNMENT.RIGHT)
        _run(p, f"{school.get('name', '')}  ·  {session}  ·  {term}", 8, color=MUTED)
        p.add_run("\t")
        _run(p, "Page ", 8, color=MUTED)
        _field(p, "PAGE")
        _run(p, " of ", 8, color=MUTED)
        _field(p, "NUMPAGES")


def _letterhead(doc, cfg, base):
    """First-page header: crest, school name, motto, address, phones and a colour rule."""
    school = cfg["school"]
    primary = cfg["colors"]["primary"]
    try:
        logo = lg.resolve(base, cfg)
    except Exception:
        logo = None
    if logo is not None:
        try:
            lp = doc.add_paragraph()
            lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            lp.paragraph_format.space_after = Pt(4)
            lp.add_run().add_picture(str(logo), width=Cm(2.6))
        except Exception as exc:  # a bad logo must never block the register
            log.warning("Skipping the school logo in the Word class register: %s", exc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _run(p, school.get("name", ""), 17, bold=True, color=primary)
    if school.get("motto"):
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(1)
        _run(q, f"“{school['motto']}”", 10, italic=True, color=GREY)
    contact = [school.get("address", "")]
    phones = school.get("phones") or []
    if phones:
        contact.append("Tel: " + "  |  ".join(str(x) for x in phones))
    contact = [c for c in contact if c]
    if contact:
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(2)
        _run(q, "  ·  ".join(contact), 9, color=GREY)
    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(4)
    rule.paragraph_format.space_after = Pt(8)
    _paragraph_bottom_border(rule, primary, "14")


def _arm_section(doc, cfg, class_name, arm, students):
    primary = cfg["colors"]["primary"]
    tint = st.tint(primary, 0.92)
    class_value = f"{class_name} {arm}"

    # heading: ARM A (left) ........ N pupils (right)
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(2)
    h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_CM), WD_TAB_ALIGNMENT.RIGHT)
    _run(h, f"ARM {str(arm).upper()}", 12, bold=True, color=primary)
    h.add_run("\t")
    _run(h, f"{len(students)} pupil{'s' if len(students) != 1 else ''}", 9, color=GREY)

    widths = (Cm(1.3), Cm(3.5), Cm(9.1), Cm(3.4))
    tbl = doc.add_table(rows=1, cols=4)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for col, w in zip(tbl.columns, widths):
        col.width = w
    headers = ("S/N", "STUDENT ID", "STUDENT NAME", "CLASS")
    for cell, text, w in zip(tbl.rows[0].cells, headers, widths):
        cell.width = w
        _shade(cell, primary)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        _run(p, text, 8.5, bold=True, color="FFFFFF")

    if students:
        for i, stu in enumerate(students, 1):
            row = tbl.add_row().cells
            vals = (str(i), stu.get("id", ""), stu.get("name", ""), class_value)
            for j, (cell, value, w) in enumerate(zip(row, vals, widths)):
                cell.width = w
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                if j == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _run(p, value, 9.5, bold=(j == 1), color=(GREY if j == 3 else INK))
                if i % 2 == 0:
                    _shade(cell, tint)
                else:
                    _shade(cell, "FFFFFF")
    else:
        row = tbl.add_row().cells
        for j, (cell, w) in enumerate(zip(row, widths)):
            cell.width = w
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            _run(p, "No pupils yet." if j == 1 else "", 9.5, italic=(j == 1), color=GREY)

    # signature block for this arm
    sig_space = doc.add_paragraph()
    sig_space.paragraph_format.space_before = Pt(8)
    sig_space.paragraph_format.space_after = Pt(0)
    sig = doc.add_table(rows=2, cols=2)
    sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    sig.autofit = False
    for j in range(2):
        for r in range(2):
            sig.rows[r].cells[j].width = Cm(CONTENT_CM / 2 - 0.3)
        _cell_bottom_border(sig.rows[0].cells[j])
        cell = sig.rows[1].cells[j]
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(0)
        _run(p, ("Class Teacher" if j == 0 else "Head Teacher") + "  ·  Signature & Date", 9, color=GREY)


def build_class_register(cfg, class_name, arms, path, base="."):
    """Build one Word class register.

    ``arms`` is a list of ``(arm_name, students)`` pairs in the school's order. Each arm gets a
    section whose own table and signature lines start on a new page. Returns ``path``.
    """
    primary = cfg["colors"]["primary"]
    school = cfg["school"]
    acad = cfg.get("academic", {})
    session = acad.get("session", "")
    term = f"Term {acad.get('term', '')}"

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10)
    _setup_header_footer(doc, cfg, class_name)
    _letterhead(doc, cfg, base)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_before = Pt(2)
    t.paragraph_format.space_after = Pt(2)
    _run(t, "CLASS REGISTER", 15, bold=True, color=INK)
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(1)
    _run(c, class_name, 12.5, bold=True, color=primary)
    total = sum(len(students) for _, students in arms)
    arm_word = "arm" if len(arms) == 1 else "arms"
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.paragraph_format.space_after = Pt(10)
    _run(meta, f"Session {session}   |   {term}   |   {len(arms)} {arm_word} · {total} pupils", 9.5, color=GREY)

    for idx, (arm, students) in enumerate(arms):
        if idx:
            doc.add_page_break()
        _arm_section(doc, cfg, class_name, arm, students)

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path
