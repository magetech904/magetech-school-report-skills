"""register-skill: master pupil register, upload template and arm-workbook register sync."""
from datetime import date

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation

from . import style as st

FIRST_ROW = 5
LAST_ROW = 204          # register capacity per arm sheet (200 pupils)
MASTER_LAST_ROW = 3004  # master register capacity (3000 pupils)
TEMPLATE_ROWS = 300     # blank rows in the upload template / current-list export
HEAD = ["S/N", "Student ID", "Student Name", "Class", "Arm", "Date Added"]
PUPIL_HEAD = ["Student ID", "Student Name", "Class", "Arm"]


def today():
    return date.today().isoformat()


def date_text(value):
    """Normalise a 'Date Added' cell to YYYY-MM-DD (or '')."""
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def _date_for(student):
    return date_text(student.get("date_added")) or today()


def _class_lists(cfg):
    classes = [c["name"] for c in cfg.get("classes", []) if c.get("name")]
    arms = sorted({a for c in cfg.get("classes", []) for a in c.get("arms", [])})
    return classes, arms


def _add_dropdown(ws, rng, items, title="Not in school setup"):
    if not items:
        return
    joined = ",".join(items)
    if len(joined) > 250:  # Excel's inline list limit
        return
    dv = DataValidation(type="list", formula1=f'"{joined}"', allow_blank=True, showErrorMessage=True,
                        errorTitle=title, error="Pick a value from the list.")
    ws.add_data_validation(dv)
    dv.add(rng)


def build_master(cfg, students, path):
    """students: list of dicts with name, id, class, arm (optional date_added)."""
    pri = cfg["colors"]["primary"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Register"
    ws.sheet_view.showGridLines = False
    ws["A1"] = f"{cfg['school']['name']}: PUPIL REGISTER"
    ws["A1"].font = st.font(14, True, pri)
    ws["A2"] = ("Master pupil list. Type or paste pupils from row 5. Student ID must be unique. "
                "Class and Arm must match the school setup. Report cards, broadsheets and class registers are updated from this file.")
    ws["A2"].font = st.font(9, False, "595959", True)
    for i, h in enumerate(HEAD, 1):
        c = ws.cell(4, i, h)
        c.font, c.fill, c.alignment, c.border = st.font(10, True, "FFFFFF"), st.fill(pri), st.center(), st.box()
    for n, s in enumerate(students, 1):
        r = FIRST_ROW + n - 1
        ws.cell(r, 1, n)
        ws.cell(r, 2, s["id"]); ws.cell(r, 3, s["name"]); ws.cell(r, 4, s["class"]); ws.cell(r, 5, s["arm"])
        ws.cell(r, 6, _date_for(s))
    for r in range(FIRST_ROW, MASTER_LAST_ROW + 1):
        for c in range(1, 7):
            cell = ws.cell(r, c)
            cell.font = st.font(10)
            cell.border = st.box("D9D9D9")
            cell.alignment = st.center(False, "left" if c == 3 else "center")
    for col, w in zip("ABCDEF", (7, 16, 36, 14, 10, 13)):
        ws.column_dimensions[col].width = w
    classes, arms = _class_lists(cfg)
    _add_dropdown(ws, f"D{FIRST_ROW}:D{MASTER_LAST_ROW}", classes)
    _add_dropdown(ws, f"E{FIRST_ROW}:E{MASTER_LAST_ROW}", arms)
    ws.conditional_formatting.add(
        f"B{FIRST_ROW}:B{MASTER_LAST_ROW}",
        FormulaRule(formula=[f'AND(B{FIRST_ROW}<>"",COUNTIF($B${FIRST_ROW}:$B${MASTER_LAST_ROW},B{FIRST_ROW})>1)'],
                    fill=st.fill("F8CBAD"), font=st.font(10, True, "9C0006")))
    ws.freeze_panes = "A5"
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path


def read_master(path):
    ws = load_workbook(path, data_only=True)["Register"]
    out = []
    for r in range(FIRST_ROW, ws.max_row + 1):
        name, sid = ws.cell(r, 3).value, ws.cell(r, 2).value
        if name and sid:
            out.append({"id": str(sid).strip(), "name": str(name).strip(),
                        "class": str(ws.cell(r, 4).value or "").strip(),
                        "arm": str(ws.cell(r, 5).value or "").strip(),
                        "date_added": date_text(ws.cell(r, 6).value)})
    return out


def duplicates(students):
    seen, dup = set(), []
    for s in students:
        if s["id"] in seen:
            dup.append(s["id"])
        seen.add(s["id"])
    return dup


def for_arm(students, class_name, arm):
    return [s for s in students if s["class"].lower() == class_name.lower() and s["arm"].lower() == arm.lower()]


def write_arm_register(ws, students):
    """Fill the Register sheet inside an arm workbook (values only, from the master)."""
    if len(students) > LAST_ROW - FIRST_ROW + 1:
        raise ValueError("Arm register capacity exceeded")
    for r in range(FIRST_ROW, LAST_ROW + 1):
        for c in range(1, 6):
            ws.cell(r, c).value = None
    for n, s in enumerate(students, 1):
        r = FIRST_ROW + n - 1
        ws.cell(r, 1, n); ws.cell(r, 2, s["id"]); ws.cell(r, 3, s["name"]); ws.cell(r, 4, s["class"]); ws.cell(r, 5, s["arm"])


def sync_arm_workbook(master_path, arm_path, class_name, arm, capacity, students=None):
    """register-sync: refresh the Register sheet of one arm workbook from the master register.

    ``students`` can pass the already-read master list so a sync over many arms reads it once."""
    if students is None:
        students = read_master(master_path)
    students = for_arm(students, class_name, arm)
    if len(students) > capacity:
        raise ValueError(f"{class_name} {arm} has {len(students)} pupils but the broadsheet holds {capacity}. Raise arm_capacity and rebuild.")
    dup = duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs: {dup}")
    wb = load_workbook(arm_path)
    write_arm_register(wb["Register"], students)
    wb.calculation.fullCalcOnLoad = True
    wb.save(arm_path)
    return len(students)


def merge_into_master(master_path, rows):
    """Add or update pupils in the master register, matching on Student ID (no duplicates).

    rows: dicts with id, name, class, arm. New pupils get today's date in 'Date Added';
    an existing pupil keeps the date they were first added. Returns (added, updated)."""
    wb = load_workbook(master_path)
    ws = wb["Register"]
    if not ws.cell(4, 6).value:
        import copy as _copy

        c = ws.cell(4, 6, "Date Added")
        e = ws.cell(4, 5)
        c.font, c.fill, c.alignment, c.border = (_copy.copy(e.font), _copy.copy(e.fill),
                                                 _copy.copy(e.alignment), _copy.copy(e.border))
    index, last = {}, FIRST_ROW - 1
    for r in range(FIRST_ROW, MASTER_LAST_ROW + 1):
        sid = ws.cell(r, 2).value
        if sid not in (None, ""):
            index[str(sid).strip()] = r
        if sid not in (None, "") or ws.cell(r, 3).value not in (None, ""):
            last = r
    added = updated = 0
    for row in rows:
        r = index.get(row["id"])
        if r is None:
            last += 1
            if last > MASTER_LAST_ROW:
                raise ValueError("Master register is full")
            r = last
            index[row["id"]] = r
            added += 1
        else:
            updated += 1
        ws.cell(r, 1, r - FIRST_ROW + 1)
        ws.cell(r, 2, row["id"]); ws.cell(r, 3, row["name"]); ws.cell(r, 4, row["class"]); ws.cell(r, 5, row["arm"])
        if not date_text(ws.cell(r, 6).value):
            ws.cell(r, 6, today())
    wb.calculation.fullCalcOnLoad = True
    wb.save(master_path)
    return added, updated


# ---------------- upload template / current pupil list ----------------
def _pupil_sheet(wb, cfg, pupils=None, capacity=TEMPLATE_ROWS):
    """A clean 'Pupils' sheet: Student ID | Student Name | Class | Arm + dropdowns."""
    pri = cfg["colors"]["primary"]
    ws = wb.create_sheet("Pupils")
    ws.sheet_view.showGridLines = False
    for i, h in enumerate(PUPIL_HEAD, 1):
        c = ws.cell(1, i, h)
        c.font, c.fill, c.alignment, c.border = st.font(10, True, "FFFFFF"), st.fill(pri), st.center(), st.box()
    for n, s in enumerate(pupils or [], 1):
        r = 2 + n - 1
        ws.cell(r, 1, s["id"]); ws.cell(r, 2, s["name"]); ws.cell(r, 3, s["class"]); ws.cell(r, 4, s["arm"])
    last = 1 + capacity
    for r in range(2, last + 1):
        for c in range(1, 5):
            cell = ws.cell(r, c)
            cell.font = st.font(10)
            cell.border = st.box("D9D9D9")
            cell.alignment = st.center(False, "left" if c == 2 else "center")
    for col, w in zip("ABCD", (16, 34, 16, 12)):
        ws.column_dimensions[col].width = w
    classes, arms = _class_lists(cfg)
    _add_dropdown(ws, f"C2:C{last}", classes)
    _add_dropdown(ws, f"D2:D{last}", arms)
    ws.conditional_formatting.add(
        f"A2:A{last}",
        FormulaRule(formula=[f'AND(A2<>"",COUNTIF($A$2:$A${last},A2)>1)'],
                    fill=st.fill("F8CBAD"), font=st.font(10, True, "9C0006")))
    ws.freeze_panes = "A2"
    ws.print_title_rows = "1:1"
    return ws


def build_template(cfg, path):
    """The Excel workbook a school fills to add pupils. 'How to use' + 'Pupils'."""
    pri = cfg["colors"]["primary"]
    wb = Workbook()
    ws = wb.active
    ws.title = "How to use"
    ws.sheet_view.showGridLines = False
    ws["A1"] = f"{cfg['school']['name']}: Pupil List Template"
    ws["A1"].font = st.font(15, True, pri)
    ws["A2"] = f"Session {cfg.get('academic', {}).get('session', '')}  ·  fill in the 'Pupils' sheet and upload this file in the app (Pupils tab)."
    ws["A2"].font = st.font(10, False, "595959")
    lines = [
        ("How to use this template", True),
        ("1. Open the 'Pupils' sheet (the second tab) and type one pupil per row.", False),
        ("2. Fill the four columns: Student ID, Student Name, Class, Arm.", False),
        ("3. Student IDs must be unique. Using the same ID again updates that pupil.", False),
        ("4. Pick Class and Arm from the dropdowns. If a class has only one arm, the arm is filled in for you.", False),
        ("5. Leave rows blank if you do not need them. Do not rename the sheets or the headings.", False),
        ("6. Save the file. In the app open Pupils, choose this file, check the preview, then add the pupils.", False),
        ("", False),
        ("Examples only — do not type on this sheet. Your real pupils go on the 'Pupils' sheet.", True),
    ]
    r = 4
    for text, bold in lines:
        ws.cell(r, 1, text).font = st.font(10, bold, pri if bold else "222222")
        r += 1
    # labelled example rows (never imported: importer only reads the Pupils sheet)
    classes = cfg.get("classes", [])
    examples = [("EXAMPLE-001", "Sample Pupil One"), ("EXAMPLE-002", "Sample Pupil Two"), ("EXAMPLE-003", "Sample Pupil Three")]
    for i, h in enumerate(PUPIL_HEAD, 1):
        c = ws.cell(r, i, h)
        c.font, c.fill, c.alignment = st.font(10, True, "FFFFFF"), st.fill(pri), st.center()
    r += 1
    for n, (sid, name) in enumerate(examples):
        cls = classes[0] if classes else {"name": "", "arms": [""]}
        cls_name = cls.get("name", "")
        arm = (cls.get("arms") or [""])[0]
        for i, v in enumerate((sid, name, cls_name, arm), 1):
            c = ws.cell(r, i, v)
            c.font = st.font(10, False, "595959", True)
            c.alignment = st.center(False, "left" if i == 2 else "center")
        r += 1
    ws.column_dimensions["A"].width = 110
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 14
    _pupil_sheet(wb, cfg, None)
    wb.active = 0
    wb.save(path)
    return path


def build_pupil_list(cfg, pupils, path):
    """The current pupil list as a clean sheet (download / re-upload friendly)."""
    wb = Workbook()
    wb.remove(wb.active)
    _pupil_sheet(wb, cfg, pupils or [])
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path
