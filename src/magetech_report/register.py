"""register-skill: master Student Register (xlsx) and sync into arm workbooks."""
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation

from . import style as st

FIRST_ROW = 5
LAST_ROW = 204          # register capacity per arm sheet (200 pupils)
MASTER_LAST_ROW = 3004  # master register capacity (3000 pupils)
HEAD = ["S/N", "Student ID", "Student Name", "Class", "Arm"]


def build_master(cfg, students, path):
    """students: list of dicts with name, id, class, arm."""
    pri, sec = cfg["colors"]["primary"], cfg["colors"]["secondary"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Register"
    ws.sheet_view.showGridLines = False
    ws["A1"] = f"{cfg['school']['name']}: STUDENT REGISTER"
    ws["A1"].font = st.font(14, True, pri)
    ws["A2"] = ("Master list. Type or paste pupils from row 5. Student ID must be unique. "
                "Class and Arm must match the school setup. Broadsheets and class registers are updated from this file.")
    ws["A2"].font = st.font(9, False, "595959", True)
    for i, h in enumerate(HEAD, 1):
        c = ws.cell(4, i, h)
        c.font, c.fill, c.alignment, c.border = st.font(10, True, "FFFFFF"), st.fill(pri), st.center(), st.box()
    for n, s in enumerate(students, 1):
        r = FIRST_ROW + n - 1
        ws.cell(r, 1, n)
        ws.cell(r, 2, s["id"]); ws.cell(r, 3, s["name"]); ws.cell(r, 4, s["class"]); ws.cell(r, 5, s["arm"])
    for r in range(FIRST_ROW, MASTER_LAST_ROW + 1):
        for c in range(1, 6):
            cell = ws.cell(r, c)
            cell.font = st.font(10)
            cell.border = st.box("D9D9D9")
            cell.alignment = st.center(False, "left" if c == 3 else "center")
    for col, w in zip("ABCDE", (7, 16, 36, 14, 10)):
        ws.column_dimensions[col].width = w
    classes = ",".join(c["name"] for c in cfg["classes"])
    arms = ",".join(sorted({a for c in cfg["classes"] for a in c["arms"]}))
    for rng, lst in ((f"D{FIRST_ROW}:D{MASTER_LAST_ROW}", classes), (f"E{FIRST_ROW}:E{MASTER_LAST_ROW}", arms)):
        dv = DataValidation(type="list", formula1=f'"{lst}"', allow_blank=True, showErrorMessage=True,
                            errorTitle="Not in school setup", error="Pick a value from the list.")
        ws.add_data_validation(dv); dv.add(rng)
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
                        "class": str(ws.cell(r, 4).value or "").strip(), "arm": str(ws.cell(r, 5).value or "").strip()})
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


def sync_arm_workbook(master_path, arm_path, class_name, arm, capacity):
    """register-sync: refresh the Register sheet of one arm workbook from the master register."""
    students = for_arm(read_master(master_path), class_name, arm)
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

    rows: dicts with id, name, class, arm. Returns (added, updated)."""
    wb = load_workbook(master_path)
    ws = wb["Register"]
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
    wb.calculation.fullCalcOnLoad = True
    wb.save(master_path)
    return added, updated
