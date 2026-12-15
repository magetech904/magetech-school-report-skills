"""broadsheet-skill: one workbook per class arm (Report, Broadsheet, Traits, Register, Settings)."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

from . import register as reg
from . import report as rep
from . import style as st
from . import terms

FIRST_COL = 4  # column D: first student
HDR_ID, HDR_NAME = 5, 6
FIRST_SUBJECT_ROW = 7
PSYCHOMOTOR = ["Handwriting", "Games / Sport", "Handling Tools", "Drawing / Painting", "Rhyme"]
EFFECTIVE = ["Punctuality", "Neatness", "Co-operation", "Health", "Speaking", "Politeness", "Attitude to Work"]
S_FIRST_GRADE = 17  # first grading row on Settings


def _title(ws, cfg, text, width_cols):
    pri = cfg["colors"]["primary"]
    ws["A1"] = "=Settings!$B$3"
    ws["A1"].font = st.font(14, True, pri)
    ws["A2"] = text
    ws["A2"].font = st.font(10, True, "595959")
    ws.sheet_view.showGridLines = False


def _student_header(ws, cfg, first, last, link_register=True, from_sheet=None):
    pri = cfg["colors"]["primary"]
    rng_id = f"Register!$B${reg.FIRST_ROW}:$B${reg.LAST_ROW}"
    rng_nm = f"Register!$C${reg.FIRST_ROW}:$C${reg.LAST_ROW}"
    for c in range(first, last + 1):
        col = L(c)
        k = c - first + 1
        ws.cell(4, c, k)
        if from_sheet:
            ws.cell(HDR_ID, c, f"={from_sheet}!{col}{HDR_ID}")
            ws.cell(HDR_NAME, c, f"={from_sheet}!{col}{HDR_NAME}")
        else:
            ws.cell(HDR_ID, c, f'=IF(INDEX({rng_id},{col}$4)="","",INDEX({rng_id},{col}$4))')
            ws.cell(HDR_NAME, c, f'=IF(INDEX({rng_nm},{col}$4)="","",INDEX({rng_nm},{col}$4))')
        for r in (4, HDR_ID, HDR_NAME):
            cell = ws.cell(r, c)
            cell.font = st.font(9, r != 4, "FFFFFF" if r != 4 else "595959")
            cell.fill = st.fill(pri) if r != 4 else st.fill("F2F2F2")
            cell.alignment = st.center()
            cell.border = st.box("FFFFFF" if r != 4 else "D9D9D9")
    ws.row_dimensions[HDR_NAME].height = 44
    ws.row_dimensions[HDR_ID].height = 18


def _settings(wb, cfg, class_name, arm):
    ws = wb["Settings"]
    pri = cfg["colors"]["primary"]
    ws.sheet_view.showGridLines = False
    ws["A1"] = "Settings (from school.config.json). Edit here to change the report header and grading."
    ws["A1"].font = st.font(11, True, pri)
    acad = cfg["academic"]
    rows = [
        (3, "School name", cfg["school"]["name"]),
        (4, "Motto", cfg["school"].get("motto", "")),
        (5, "Address", cfg["school"]["address"]),
        (6, "Phone / hotlines", "   |   ".join(cfg["school"]["phones"])),
        (7, "Session", acad["session"]),
        (8, "Term", {1: "1ST TERM", 2: "2ND TERM", 3: "3RD TERM"}[acad["term"]]),
        (9, "Term ends", acad.get("term_ends", "")),
        (10, "Next term begins", acad.get("next_term_begins", "")),
        (11, "Class", f"{class_name} {arm}"),
        (12, "Class teacher", cfg.get("staff", {}).get("class_teacher", "")),
        (13, "Head teacher", cfg.get("staff", {}).get("head_teacher", "")),
    ]
    for r, k, v in rows:
        ws.cell(r, 1, k).font = st.font(10, True)
        c = ws.cell(r, 2, v)
        c.font = st.font(10, color="0000FF")  # hardcoded input
    ws["A15"] = "Grading scale (ascending). Input cells in blue."
    ws["A15"].font = st.font(10, True, pri)
    for i, h in enumerate(("Min score", "Grade", "Remark"), 1):
        c = ws.cell(16, i, h)
        c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(pri), st.center()
    grading = sorted(cfg["grading"], key=lambda g: g["min"])
    for i, g in enumerate(grading):
        r = S_FIRST_GRADE + i
        for j, v in enumerate((g["min"], g["grade"], g["remark"]), 1):
            c = ws.cell(r, j, v)
            c.font, c.border, c.alignment = st.font(10, color="0000FF"), st.box(), st.center()
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["C"].width = 22
    return S_FIRST_GRADE, S_FIRST_GRADE + len(grading) - 1


def build_arm_workbook(cfg, class_name, arm, students, subjects, path, scores=None, traits=None):
    """scores: {student_index: {subject: [comp values...]}} (optional, demo/import). traits: {idx: {...}}"""
    term = cfg["academic"]["term"]
    comps = terms.for_config(cfg)
    cap = int(cfg.get("arm_capacity", 40))
    if len(students) > cap:
        raise ValueError(f"{len(students)} pupils exceed arm_capacity {cap}")
    last = FIRST_COL + cap - 1
    lastL = L(last)
    pri, sec = cfg["colors"]["primary"], cfg["colors"]["secondary"]

    wb = Workbook()
    wb.active.title = "Report"
    for n in ("Broadsheet", "Traits", "Register", "Settings"):
        wb.create_sheet(n)

    # ---- Register (values synced from master) ----
    rs = wb["Register"]
    rs.sheet_view.showGridLines = False
    rs["A1"] = "Register (synced from the pupil register. Do not type here; edit the master register)."
    rs["A1"].font = st.font(11, True, pri)
    for i, h in enumerate(reg.HEAD[:5], 1):
        c = rs.cell(4, i, h)
        c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(pri), st.center()
    reg.write_arm_register(rs, students)
    for r in range(reg.FIRST_ROW, reg.LAST_ROW + 1):
        for c in range(1, 6):
            rs.cell(r, c).font = st.font(10)
    for col, w in zip("ABCDE", (7, 16, 36, 14, 10)):
        rs.column_dimensions[col].width = w

    g_first, g_last = _settings(wb, cfg, class_name, arm)

    # ---- Broadsheet ----
    ws = wb["Broadsheet"]
    _title(ws, cfg, f"BROADSHEET: {class_name} {arm}  |  {{term}}".replace("{term}", "see Settings"), last)
    ws["A2"] = '="BROADSHEET: "&Settings!$B$11&"   |   "&Settings!$B$8&"   |   SESSION "&Settings!$B$7'
    for i, h in enumerate(("SUBJECT", "COMPONENT", "MAX"), 1):
        for r in (4, HDR_ID, HDR_NAME):
            c = ws.cell(r, i)
            c.fill = st.fill(pri) if r != 4 else st.fill("F2F2F2")
            c.border = st.box("FFFFFF")
    ws.cell(4, 1, "STUDENT NO.").font = st.font(9, True, "595959")
    ws.cell(HDR_ID, 1, "STUDENT ID").font = st.font(9, True, "FFFFFF")
    ws.cell(HDR_NAME, 1, "STUDENT NAME").font = st.font(9, True, "FFFFFF")
    _student_header(ws, cfg, FIRST_COL, last)

    r = FIRST_SUBJECT_ROW
    blocks = []
    tmax = sum(c.max_marks for c in comps)
    for si, subj in enumerate(subjects):
        start = r
        comp_rows = []
        band = si % 2 == 0
        for comp in comps:
            ws.cell(r, 2, comp.label).alignment = st.left(False, 1)
            ws.cell(r, 3, comp.max_marks).alignment = st.center(False)
            dv = DataValidation(type="decimal", operator="between", formula1="0", formula2=str(comp.max_marks),
                                allow_blank=True, showErrorMessage=True, errorTitle="Invalid score",
                                error=f"Enter a number from 0 to {comp.max_marks}.")
            ws.add_data_validation(dv)
            dv.add(f"{L(FIRST_COL)}{r}:{lastL}{r}")
            comp_rows.append(r)
            for c in range(FIRST_COL, last + 1):
                cell = ws.cell(r, c)
                cell.alignment, cell.font, cell.border = st.center(False), st.font(10, color="0000FF"), st.box("D9D9D9")
            r += 1
        ws.cell(r, 2, "Total").font = st.font(10, True, pri)
        ws.cell(r, 2).alignment = st.left(False, 1)
        ws.cell(r, 3, tmax).alignment = st.center(False)
        for c in range(FIRST_COL, last + 1):
            col = L(c)
            cell = ws.cell(r, c, f'=IF(COUNT({col}{comp_rows[0]}:{col}{comp_rows[-1]})=0,"",SUM({col}{comp_rows[0]}:{col}{comp_rows[-1]}))')
            cell.font, cell.alignment, cell.border = st.font(10, True, pri), st.center(False), st.box("D9D9D9")
            cell.fill = st.fill(st.tint(pri, 0.9))
        for rr in range(start, r + 1):
            for c in (2, 3):
                cell = ws.cell(rr, c)
                if cell.font.b is not True:
                    cell.font = st.font(10)
                cell.border = st.box("D9D9D9")
                if rr == r:
                    cell.fill = st.fill(st.tint(pri, 0.9))
        ws.merge_cells(start_row=start, end_row=r, start_column=1, end_column=1)
        a = ws.cell(start, 1, subj)
        a.font, a.alignment, a.border = st.font(10, True), st.left(True, 1), st.box("D9D9D9")
        blocks.append({"subject": subj, "comp_rows": comp_rows, "total": r})
        r += 1

    first_s, last_s = FIRST_SUBJECT_ROW, r - 1
    B = f"$B${first_s}:$B${last_s}"
    sumrows = {}
    labels = [("tot", "OVERALL TOTAL"), ("max", "MAX OBTAINABLE"), ("pct", "PERCENTAGE"), ("pos", "POSITION IN CLASS"), ("grade", "OVERALL GRADE")]
    for key, label in labels:
        sumrows[key] = r
        ws.merge_cells(start_row=r, end_row=r, start_column=1, end_column=3)
        c = ws.cell(r, 1, label)
        c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(sec if key in ("pos", "grade") else pri), st.left(False, 1)
        r += 1
    t, m, p, o, g = (sumrows[k] for k in ("tot", "max", "pct", "pos", "grade"))
    gr_min = f"Settings!$A${g_first}:$A${g_last}"
    gr_grade = f"Settings!$B${g_first}:$B${g_last}"
    for c in range(FIRST_COL, last + 1):
        col = L(c)
        cnt = f'COUNTIFS({B},"Total",{col}${first_s}:{col}${last_s},">=0")'
        ws.cell(t, c, f'=IF({col}${HDR_ID}="","",IF({cnt}=0,"",SUMIF({B},"Total",{col}${first_s}:{col}${last_s})))')
        ws.cell(m, c, f'=IF({col}{t}="","",SUMIFS($C${first_s}:$C${last_s},{B},"Total",{col}${first_s}:{col}${last_s},">=0"))')
        ws.cell(p, c, f'=IF({col}{t}="","",{col}{t}/{col}{m})')
        ws.cell(o, c, f'=IF({col}{t}="","",RANK({col}{t},${L(FIRST_COL)}${t}:${lastL}${t},0))')
        ws.cell(g, c, f'=IF({col}{p}="","",INDEX({gr_grade},MATCH(ROUND({col}{p}*100,1),{gr_min},1)))')
        for rr in (t, m, p, o, g):
            cell = ws.cell(rr, c)
            cell.font, cell.alignment, cell.border = st.font(10, True, pri), st.center(False), st.box("D9D9D9")
        ws.cell(p, c).number_format = "0.0%"
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 6
    for c in range(FIRST_COL, last + 1):
        ws.column_dimensions[L(c)].width = 12
    ws.freeze_panes = f"{L(FIRST_COL)}{FIRST_SUBJECT_ROW}"
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_cols, ws.print_title_rows = "A:C", "4:6"
    ws.print_area = f"A1:{lastL}{g}"
    ws.print_options.horizontalCentered = True

    # ---- Traits & remarks ----
    tw = wb["Traits"]
    _title(tw, cfg, "", last)
    tw["A2"] = '="PSYCHOMOTOR, EFFECTIVE AREAS AND REMARKS: "&Settings!$B$11&"   |   "&Settings!$B$8'
    tw["A1"].font = st.font(14, True, pri)
    tw.cell(4, 1, "STUDENT NO.").font = st.font(9, True, "595959")
    for i in (1, 2, 3):
        for r_ in (HDR_ID, HDR_NAME):
            tw.cell(r_, i).fill = st.fill(pri)
    tw.cell(HDR_ID, 1, "STUDENT ID").font = st.font(9, True, "FFFFFF")
    tw.cell(HDR_NAME, 1, "STUDENT NAME").font = st.font(9, True, "FFFFFF")
    _student_header(tw, cfg, FIRST_COL, last, from_sheet="Broadsheet")
    psy_cfg = cfg.get("psychomotor_skills", PSYCHOMOTOR)
    eff_cfg = cfg.get("effective_areas", EFFECTIVE)
    trait_rows = {}
    r = 7
    for title, items in (("PSYCHOMOTOR SKILLS  (rate 1 to 5)", psy_cfg), ("EFFECTIVE AREAS  (rate 1 to 5)", eff_cfg)):
        tw.merge_cells(start_row=r, end_row=r, start_column=1, end_column=last)
        c = tw.cell(r, 1, title)
        c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(sec), st.left(False, 1)
        r += 1
        dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True,
                            showErrorMessage=True, errorTitle="Rating", error="Enter a whole number from 1 to 5.")
        tw.add_data_validation(dv)
        for it in items:
            tw.cell(r, 1, it).font = st.font(10, True)
            tw.cell(r, 1).alignment = st.left(False, 1)
            dv.add(f"{L(FIRST_COL)}{r}:{lastL}{r}")
            for c in range(FIRST_COL, last + 1):
                cell = tw.cell(r, c)
                cell.font, cell.alignment, cell.border = st.font(10, color="0000FF"), st.center(False), st.box("D9D9D9")
            trait_rows[it] = r
            r += 1
    tw.merge_cells(start_row=r, end_row=r, start_column=1, end_column=last)
    c = tw.cell(r, 1, "REMARKS")
    c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(sec), st.left(False, 1)
    r += 1
    rem_rows = {}
    for key, label in (("teacher", "Class teacher's remark"), ("head", "Head teacher's remark")):
        tw.cell(r, 1, label).font = st.font(10, True)
        tw.cell(r, 1).alignment = st.left(True, 1)
        tw.row_dimensions[r].height = 78
        for c in range(FIRST_COL, last + 1):
            cell = tw.cell(r, c)
            cell.font, cell.alignment, cell.border = st.font(9, color="0000FF"), st.left(True), st.box("D9D9D9")
        rem_rows[key] = r
        r += 1
    tw.column_dimensions["A"].width = 24
    tw.column_dimensions["B"].width = 4
    tw.column_dimensions["C"].width = 4
    for c in range(FIRST_COL, last + 1):
        tw.column_dimensions[L(c)].width = 18
    tw.freeze_panes = f"{L(FIRST_COL)}7"

    # ---- optional pre-filled data (demo or import) ----
    if scores:
        for idx, per_subject in scores.items():
            col = FIRST_COL + idx
            for blk in blocks:
                vals = per_subject.get(blk["subject"])
                if vals:
                    for rr, v in zip(blk["comp_rows"], vals):
                        ws.cell(rr, col, v)
    if traits:
        for idx, d in traits.items():
            col = FIRST_COL + idx
            for name, v in d.get("ratings", {}).items():
                tw.cell(trait_rows[name], col, v)
            tw.cell(rem_rows["teacher"], col, d.get("teacher", ""))
            tw.cell(rem_rows["head"], col, d.get("head", ""))

    lay = {"first": L(FIRST_COL), "last": lastL, "blocks": blocks, "rows": sumrows,
           "psy": [(n, trait_rows[n]) for n in psy_cfg], "eff": [(n, trait_rows[n]) for n in eff_cfg],
           "rem": rem_rows, "g_first": g_first, "g_last": g_last, "comps": comps,
           "default_id": students[0]["id"] if students else None, "first_id": reg.FIRST_ROW, "last_id": reg.LAST_ROW}
    rep.build_report(wb, cfg, lay, Path(cfg.get("_base", ".")))
    wb.calculation.fullCalcOnLoad = True
    wb.active = 0
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return lay
