"""Read a pupil list (xlsx or csv) and check it against the school setup. Pure functions, no web code."""
import csv
import io

from openpyxl import load_workbook

SYN = {
    "id": {"student id", "id", "id number", "id no", "id code", "admission no", "admission number", "pupil id", "reg no"},
    "name": {"student name", "name", "pupil name", "full name", "pupil", "student"},
    "class": {"class", "level", "grade"},
    "arm": {"arm", "class arm", "section", "stream", "division"},
}
MAX_ROWS = 5000


def _norm(h):
    return " ".join(str(h or "").strip().lower().replace("_", " ").replace(".", " ").split())


def _tables_from_xlsx(data):
    """Every sheet as a table of rows. 'Pupils' and 'Register' come first so the upload
    template's 'How to use' examples are never mistaken for pupils."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        order = [sn for sn in ("Pupils", "Register") if sn in wb.sheetnames]
        order += [sn for sn in wb.sheetnames if sn not in order]
        return [[list(r) for r in wb[sn].iter_rows(values_only=True)] for sn in order]
    finally:
        wb.close()


def _rows_from_csv(data):
    text = data.decode("utf-8-sig", errors="replace")
    return [r for r in csv.reader(io.StringIO(text))]


def _find_header(table):
    """Return (header_index, {key: column}) for a table, or (None, None)."""
    for i, row in enumerate(table[:15]):
        found = {}
        for j, cell in enumerate(row or []):
            n = _norm(cell)
            for key, names in SYN.items():
                if n in names and key not in found:
                    found[key] = j
        if "id" in found and "name" in found:
            return i, found
    return None, None


def read(data: bytes, filename: str):
    """Return raw pupil dicts: id, name, class, arm (strings, possibly blank).

    Reads the first sheet (or CSV) that has Student ID / Student Name headings, preferring the
    'Pupils' sheet then 'Register', so the template's 'How to use' examples are never imported."""
    fn = (filename or "").lower()
    if fn.endswith(".csv"):
        tables = [_rows_from_csv(data)]
    elif fn.endswith(".xlsx"):
        tables = _tables_from_xlsx(data)
    else:
        raise ValueError("Please upload an Excel (.xlsx) or CSV (.csv) file.")
    table, header_i, cols = None, None, None
    for candidate in tables:
        header_i, cols = _find_header(candidate)
        if header_i is not None:
            table = candidate
            break
    if header_i is None:
        raise ValueError("I could not find the columns. The first rows need headings like 'Student ID' and 'Student Name'.")
    out = []
    for row in table[header_i + 1: header_i + 1 + MAX_ROWS]:
        def get(key):
            return (str(row[cols[key]]).strip()
                    if key in cols and cols[key] < len(row) and row[cols[key]] is not None else "")
        rec = {"id": get("id"), "name": get("name"), "class": get("class"), "arm": get("arm")}
        if any(rec.values()):
            out.append(rec)
    return out


def check(rows, cfg, default_class="", default_arm=""):
    """Validate against the school setup. Returns (good, problems).

    Blank class/arm are filled from the defaults, or automatically when the school has only one choice.
    Class and arm are matched ignoring case and normalised to the school's own spelling."""
    classes = {c["name"].lower(): c for c in cfg["classes"]}
    good, problems, seen = [], [], set()
    for n, r in enumerate(rows, 1):
        r = dict(r)
        cname = r["class"] or default_class or (cfg["classes"][0]["name"] if len(cfg["classes"]) == 1 else "")
        c = classes.get(cname.lower())
        arm = r["arm"] or default_arm or (c["arms"][0] if c and len(c["arms"]) == 1 else "")
        issue = None
        if not r["id"]:
            issue = "missing Student ID"
        elif not r["name"]:
            issue = "missing name"
        elif not cname:
            issue = "missing class"
        elif c is None:
            issue = f"class '{cname}' is not in your setup"
        elif not arm:
            issue = "missing arm"
        else:
            canon = {a.lower(): a for a in c["arms"]}.get(arm.lower())
            if canon is None:
                issue = f"arm '{arm}' is not in {c['name']}"
        if not issue and r["id"] in seen:
            issue = "Student ID repeated in this file"
        if issue:
            problems.append({"row": n, "id": r["id"], "name": r["name"], "issue": issue})
            continue
        seen.add(r["id"])
        good.append({"id": r["id"], "name": r["name"].upper(), "class": c["name"], "arm": canon})
    return good, problems
