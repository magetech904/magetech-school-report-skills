"""report-skill: print-ready A4 report card. First sheet of every arm workbook, fed from the Broadsheet."""
import logging
from pathlib import Path

from openpyxl.drawing.image import Image as XLImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils.units import pixels_to_EMU
from openpyxl.worksheet.datavalidation import DataValidation

from . import logo as lg
from . import style as st

log = logging.getLogger("magetech_report.report")

IDX = "$J$8"  # helper: column index of the selected pupil in the broadsheet (outside the print area)


def _pick(sheet, row, first, last):
    rng = f"{sheet}!${first}${row}:${last}${row}"
    return f'IF({IDX}=0,"",IF(INDEX({rng},{IDX})="","",INDEX({rng},{IDX})))'


def _m(ws, rng, value=None, f=None, fl=None, al=None, bd=None, nf=None):
    ws.merge_cells(rng)
    first = rng.split(":")[0]
    c = ws[first]
    if value is not None:
        c.value = value
    if f: c.font = f
    if fl: c.fill = fl
    if al: c.alignment = al
    if nf: c.number_format = nf
    if bd:
        for row in ws[rng]:
            for cell in row:
                cell.border = bd
    return c


def build_report(wb, cfg, lay, base):
    ws = wb["Report"]
    pri, sec = cfg["colors"]["primary"], cfg["colors"]["secondary"]
    light = st.tint(pri, 0.92)
    first, last = lay["first"], lay["last"]
    rows = lay["rows"]
    ws.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFGH", (5, 31, 9, 9, 9, 10, 8, 17)):  # keep in sync with `widths` below
        ws.column_dimensions[col].width = w

    # ---- header: logo centered on top, school details centered beneath ----
    widths = [5, 31, 9, 9, 9, 10, 8, 17]
    px = [int(w * 7 + 5) for w in widths]          # approx pixel width per column
    total_px = sum(px)
    for r, h in ((1, 66), (2, 25), (3, 16), (4, 15), (5, 15), (6, 4)):
        ws.row_dimensions[r].height = h
    _m(ws, "A2:H2", "=Settings!$B$3", st.font(17, True, pri), al=st.center())
    _m(ws, "A3:H3", '=IF(Settings!$B$4="","","“"&Settings!$B$4&"”")', st.font(10, False, sec, True), al=st.center())
    _m(ws, "A4:H4", "=Settings!$B$5", st.font(9, False, "404040"), al=st.center())
    _m(ws, "A5:H5", '="Tel: "&Settings!$B$6', st.font(9, False, "404040"), al=st.center())
    for c in "ABCDEFGH":
        ws[f"{c}6"].fill = st.fill(sec)
    # The logo is resolved from disk (config path, else any assets/logo.*) and a broken
    # picture must never block the workbook: fall back to no logo and keep going.
    try:
        logo = lg.resolve(base, cfg)
    except Exception:
        logo = None
    if logo is not None:
        try:
            img = XLImage(str(logo))
            w_px, h_px = 84, 82
            img.width, img.height = w_px, h_px
            left_px = (total_px - w_px) // 2
            col, acc = 0, 0
            while col < len(px) - 1 and acc + px[col] <= left_px:
                acc += px[col]
                col += 1
            marker = AnchorMarker(col=col, colOff=pixels_to_EMU(left_px - acc), row=0, rowOff=pixels_to_EMU(3))
            img.anchor = OneCellAnchor(_from=marker, ext=XDRPositiveSize2D(pixels_to_EMU(w_px), pixels_to_EMU(h_px)))
            ws.add_image(img)
        except Exception as exc:
            log.warning("Skipping the school logo in the report workbook: %s", exc)
    _m(ws, "A7:H7", '="TERMINAL REPORT SHEET   |   "&Settings!$B$8&"   |   SESSION "&Settings!$B$7',
       st.font(11, True, "FFFFFF"), st.fill(pri), st.center())
    ws.row_dimensions[7].height = 22

    # ---- pupil information ----
    lab = st.font(8, True, "595959")
    val = st.font(11, True, "111111")
    cell_b = st.box("BFBFBF")
    info = [
        (8, "PUPIL NAME", _pick("Broadsheet", 6, first, last), "PUPIL ID (select)", None),
        (9, "CLASS", "=Settings!$B$11", "NO. IN CLASS", f'=SUMPRODUCT(--(Broadsheet!${first}$5:${last}$5<>""))'),
        (10, "OVERALL TOTAL", f'=IF({IDX}=0,"",{_pick("Broadsheet", rows["tot"], first, last)}&" / "&{_pick("Broadsheet", rows["max"], first, last)})',
         "POSITION IN CLASS", None),
        (11, "PERCENTAGE", "=" + _pick("Broadsheet", rows["pct"], first, last), "OVERALL GRADE", "=" + _pick("Broadsheet", rows["grade"], first, last)),
        (12, "TERM ENDS", "=Settings!$B$9", "NEXT TERM BEGINS", "=Settings!$B$10"),
    ]
    ws.merge_cells("A8:A12")
    ws["A8"].fill = st.fill(sec)
    for r, l1, v1, l2, v2 in info:
        ws.row_dimensions[r].height = 24
        ws.cell(r, 2, l1).font, ws.cell(r, 2).fill, ws.cell(r, 2).alignment = lab, st.fill(light), st.left(False, 1)
        ws.cell(r, 2).border = cell_b
        _m(ws, f"C{r}:E{r}", v1 if str(v1).startswith("=") else "=" + v1, val, al=st.left(False, 1), bd=cell_b)
        _m(ws, f"F{r}:G{r}", l2, lab, st.fill(light), st.left(False, 1), cell_b)
        c = ws.cell(r, 8)
        c.border, c.font, c.alignment = cell_b, val, st.center(False)
        if v2:
            c.value = v2 if v2.startswith("=") else "=" + v2
    ws["C11"].number_format = "0.0%"
    # selector + position
    ws["H8"].fill = st.fill("FFF2CC")
    ws["H8"].font = st.font(11, True, "7F3F00")
    dv = DataValidation(type="list",
                        formula1=f"=OFFSET(Register!$B${lay['first_id']},0,0,MAX(1,COUNTA(Register!$B${lay['first_id']}:$B${lay['last_id']})),1)",
                        allow_blank=True, showErrorMessage=True, errorTitle="Unknown pupil", error="Pick a pupil ID from the list.")
    ws.add_data_validation(dv)
    dv.add("H8")
    n = _pick("Broadsheet", rows["pos"], first, last)
    ws["H10"] = (f'=IF({IDX}=0,"",IF({n}="","",{n}&IF(AND(MOD({n},100)>=11,MOD({n},100)<=13),"th",'
                 f'CHOOSE(MIN(MOD({n},10)+1,5),"th","st","nd","rd","th"))))')
    ws[IDX.replace("$", "")] = f'=IF($H$8="",0,IFERROR(MATCH($H$8,Broadsheet!${first}$5:${last}$5,0),0))'
    if lay.get("default_id"):
        ws["H8"] = lay["default_id"]
    ws["J8"].font = st.font(8, False, "FFFFFF")

    # ---- subject table ----
    hr = 14
    ws.row_dimensions[13].height = 8
    ws.row_dimensions[hr].height = 30
    comps = lay["comps"]
    heads = [("A", "S/N"), ("B", "SUBJECT")]
    for c in ("A", "B", "F", "G", "H"):
        pass
    cols = ["C", "D", "E"]
    spans = []
    if len(comps) == 2:
        spans = [("C", "D", f"{comps[0].label.upper()}\n/{comps[0].max_marks}"), ("E", "E", f"{comps[1].label.upper()}\n/{comps[1].max_marks}")]
    else:
        spans = [(cols[i], cols[i], f"{c.label.upper()}\n/{c.max_marks}") for i, c in enumerate(comps)]
    tmax = sum(c.max_marks for c in comps)
    hdrs = [("A", "A", "S/N"), ("B", "B", "SUBJECT")] + spans + [("F", "F", f"TOTAL\n/{tmax}"), ("G", "G", "GRADE"), ("H", "H", "REMARK")]
    for a, b, t in hdrs:
        _m(ws, f"{a}{hr}:{b}{hr}", t, st.font(9, True, "FFFFFF"), st.fill(pri), st.center(), st.box("FFFFFF"))
    g1, g2 = lay["g_first"], lay["g_last"]
    mins = f"Settings!$A${g1}:$A${g2}"
    r = hr + 1
    for i, blk in enumerate(lay["blocks"]):
        ws.row_dimensions[r].height = 19
        bg = st.fill(light) if i % 2 else None
        ws.cell(r, 1, i + 1)
        ws.cell(r, 2, blk["subject"])
        targets = [(s[0], s[1]) for s in spans]
        for (a, b, _), src in zip(spans, blk["comp_rows"]):
            if a != b:
                ws.merge_cells(f"{a}{r}:{b}{r}")
            ws[f"{a}{r}"] = "=" + _pick("Broadsheet", src, first, last)
        ws[f"F{r}"] = "=" + _pick("Broadsheet", blk["total"], first, last)
        ws[f"G{r}"] = f'=IF(F{r}="","",INDEX(Settings!$B${g1}:$B${g2},MATCH(F{r},{mins},1)))'
        ws[f"H{r}"] = f'=IF(F{r}="","",INDEX(Settings!$C${g1}:$C${g2},MATCH(F{r},{mins},1)))'
        for c in "ABCDEFGH":
            cell = ws[f"{c}{r}"]
            cell.border = st.box("BFBFBF")
            cell.font = st.font(10, c in "FG", pri if c in "FG" else "222222")
            cell.alignment = st.left(False, 1) if c == "B" else st.center(False)
            if bg: cell.fill = bg
        r += 1
    table_end = r - 1

    # ---- psychomotor / effective areas ----
    r += 1
    top = r
    _m(ws, f"A{r}:D{r}", "PSYCHOMOTOR SKILLS", st.font(9, True, "FFFFFF"), st.fill(sec), st.left(False, 1))
    _m(ws, f"E{r}:H{r}", "EFFECTIVE AREAS", st.font(9, True, "FFFFFF"), st.fill(sec), st.left(False, 1))
    ws.row_dimensions[r].height = 18
    r += 1
    nrows = max(len(lay["psy"]), len(lay["eff"]))
    tw = lambda row: _pick("Traits", row, first, last)

    def dots(row):
        v = tw(row)
        return f'=IF({v}="","",REPT("●",{v})&REPT("○",5-{v}))'

    for k in range(nrows):
        ws.row_dimensions[r + k].height = 18
        for side_, items, c_lab, c_val, c_end in (("psy", lay["psy"], "A", "C", "D"), ("eff", lay["eff"], "E", "G", "H")):
            if k < len(items):
                name, row = items[k]
                _m(ws, f"{c_lab}{r+k}:{chr(ord(c_val)-1)}{r+k}", name, st.font(9), al=st.left(False, 1), bd=st.box("BFBFBF"))
                _m(ws, f"{c_val}{r+k}:{c_end}{r+k}", dots(row), st.font(10, False, pri), al=st.center(False), bd=st.box("BFBFBF"))
            else:
                _m(ws, f"{c_lab}{r+k}:{c_end}{r+k}", None, bd=st.box("E7E6E6"))
    r += nrows
    _m(ws, f"A{r}:H{r}", "Rating key:  ●●●●● 5 Excellent   ●●●●○ 4 Very Good   ●●●○○ 3 Good   ●●○○○ 2 Fair   ●○○○○ 1 Poor",
       st.font(8, False, "595959", True), al=st.center(False))
    r += 2

    # ---- remarks and signatures ----
    for key, label, nm in (("teacher", "CLASS TEACHER'S REMARK", "=Settings!$B$12"), ("head", "HEAD TEACHER'S REMARK", "=Settings!$B$13")):
        ws.row_dimensions[r].height = 18
        ws.row_dimensions[r + 1].height = 34
        ws.row_dimensions[r + 2].height = 24
        _m(ws, f"A{r}:H{r}", label, st.font(9, True, "FFFFFF"), st.fill(pri), st.left(False, 1))
        _m(ws, f"A{r+1}:H{r+1}", "=" + _pick("Traits", lay["rem"][key], first, last), st.font(10, False, "222222", True),
           al=st.left(True, 1), bd=st.box("BFBFBF"))
        _m(ws, f"A{r+2}:D{r+2}", f'="Name:  "&{nm[1:]}', st.font(9, True), al=st.left(False, 1))
        _m(ws, f"E{r+2}:H{r+2}", "Signature & Date:", st.font(9, True), al=st.left(False, 1))
        for c in "EFGH":
            ws[f"{c}{r+2}"].border = st.Border(bottom=st.side("808080"))
        r += 4
    end = r - 2

    ws.print_area = f"A1:H{end}"
    ws.page_setup.orientation, ws.page_setup.paperSize = "portrait", ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    ws.oddFooter.center.text = "Generated with Magetech School Report Skills"
    ws.oddFooter.center.size = 7
    return ws
