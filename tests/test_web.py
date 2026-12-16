import io
import tempfile
import unittest
from pathlib import Path

from httpx_free_client import TestClient
from magetech_report.web.app import create_app

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / "examples" / "assets" / "fmis_logo.jpg"


def payload(style="two_ca"):
    return {
        "school": {"name": "Test School", "motto": "Work", "address": "1 Road", "phones": ["0800"]},
        "colors": {"primary": "#112233", "secondary": "#AA7733", "text": "#222222"},
        "academic": {"session": "2026/2027", "term": 2, "assessment_style": style, "term_ends": "", "next_term_begins": ""},
        "staff": {"class_teacher": "", "head_teacher": ""},
        "classes": [{"name": "Prep 1", "arms": ["Upper"]}, {"name": "Grade 1", "arms": ["A", "B"]}],
        "subjects": {"Prep 1": ["Reading", "Number"], "Grade 1": ["English", "Maths"]},
        "grading": [{"min": 0, "grade": "E", "remark": "Poor"}, {"min": 50, "grade": "C", "remark": "Good"}, {"min": 70, "grade": "A", "remark": "Excellent"}],
        "arm_capacity": 10,
    }


def xlsx_bytes(rows, header=("Student ID", "Student Name", "Class", "Arm")):
    wb = Workbook(); ws = wb.active
    ws.append(list(header))
    for r in rows:
        ws.append(list(r))
    b = io.BytesIO(); wb.save(b)
    return b.getvalue()


class Web(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = TestClient(create_app(self.tmp.name, auth=False), base_url="http://127.0.0.1")

    def tearDown(self):
        self.tmp.cleanup()

    def setup_school(self, **kw):
        r = self.c.post("/api/config", json=payload(**kw))
        self.assertEqual(r.status_code, 200, r.text)
        r = self.c.post("/api/build", json={})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_page_and_empty_state(self):
        self.assertIn("Magetech", self.c.get("/").text)
        s = self.c.get("/api/state").json()
        self.assertFalse(s["configured"])
        self.assertEqual(self.c.post("/api/build", json={}).status_code, 409)

    def test_invalid_config_gives_plain_messages(self):
        p = payload(); p["school"]["name"] = ""; p["subjects"]["Prep 1"] = []
        r = self.c.post("/api/config", json=p)
        self.assertEqual(r.status_code, 422)
        msgs = r.json()["errors"]
        self.assertIn("Please enter the school name.", msgs)
        self.assertIn("Please add the subjects for Prep 1.", msgs)

    def test_build_with_no_pupils_then_import_later(self):
        res = self.setup_school()
        self.assertEqual(len(res["created"]), 3)
        files = self.c.get("/api/state").json()["files"]
        self.assertTrue(any(f["kind"] == "register" for f in files))
        self.assertEqual(sum(1 for f in files if f["kind"] == "workbook"), 3)
        data = xlsx_bytes([("A1", "ada one", "prep 1", "upper"), ("A2", "bola two", "Grade 1", "b"),
                           ("A1", "dup", "Prep 1", "Upper"), ("A3", "", "Prep 1", "Upper"), ("A4", "zed", "Prep 9", "X")])
        pv = self.c.post("/api/register/preview", files={"file": ("p.xlsx", data)}).json()
        self.assertEqual((pv["ok"], pv["problem_count"]), (2, 3))
        im = self.c.post("/api/register/import", files={"file": ("p.xlsx", data)}).json()
        self.assertEqual((im["added"], im["updated"]), (2, 0))
        # importing again updates, never duplicates
        im2 = self.c.post("/api/register/import", files={"file": ("p.xlsx", data)}).json()
        self.assertEqual((im2["added"], im2["updated"]), (0, 2))
        self.assertEqual(self.c.get("/api/pupils").json()["total"], 2)
        names = [p["name"] for p in self.c.get("/api/pupils", params={"q": "ada"}).json()["pupils"]]
        self.assertEqual(names, ["ADA ONE"])

    def test_csv_and_default_arm(self):
        self.setup_school()
        csvb = b"PUPIL NAME,ID CODE,CLASS\nKemi Two,K2,Prep 1\n"
        im = self.c.post("/api/register/import", files={"file": ("x.csv", csvb)}).json()
        self.assertEqual(im["added"], 1)  # Prep 1 has a single arm, so it is filled in
        csv2 = b"Student Name,Student ID,Class\nLee,L1,Grade 1\n"
        pv = self.c.post("/api/register/preview", files={"file": ("y.csv", csv2)}).json()
        self.assertEqual(pv["problem_count"], 1)  # Grade 1 has two arms: ask the user
        pv = self.c.post("/api/register/preview", files={"file": ("y.csv", csv2)}, data={"default_arm": "B"}).json()
        self.assertEqual(pv["problem_count"], 0)

    def test_manual_pupil_and_files(self):
        self.setup_school()
        r = self.c.post("/api/pupils", json={"id": "M1", "name": "Mimi", "cls": "Grade 1", "arm": "A"})
        self.assertEqual(r.status_code, 200)
        bad = self.c.post("/api/pupils", json={"id": "M2", "name": "X", "cls": "Grade 1", "arm": "Q"})
        self.assertEqual(bad.status_code, 400)
        f = next(f for f in self.c.get("/api/state").json()["files"]
                 if f["kind"] == "workbook" and f["name"].startswith("Grade 1 A - "))
        d = self.c.get("/api/download", params={"path": f["path"]})
        self.assertEqual(d.status_code, 200)
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(d.content))
        self.assertEqual(wb["Register"]["C5"].value, "MIMI")

    def test_one_ca_style_reaches_workbook(self):
        self.setup_school(style="one_ca")
        from openpyxl import load_workbook
        f = next(f for f in self.c.get("/api/state").json()["files"]
                 if f["kind"] == "workbook" and f["name"].startswith("Grade 1 A - "))
        b = load_workbook(io.BytesIO(self.c.get("/api/download", params={"path": f["path"]}).content))["Broadsheet"]
        self.assertEqual([b.cell(r, 2).value for r in (7, 8, 9)], ["CA", "Exam", "Total"])

    def test_download_cannot_escape_workspace(self):
        self.setup_school()
        for bad in ("../../etc/passwd", "school.config.json", "output/../school.config.json", "/etc/passwd"):
            self.assertEqual(self.c.get("/api/download", params={"path": bad}).status_code, 404, bad)

    def test_other_hosts_refused(self):
        evil = TestClient(create_app(self.tmp.name, auth=False), base_url="http://evil.example")
        self.assertEqual(evil.get("/api/state").status_code, 400)

    def test_logo_checks(self):
        bad = self.c.post("/api/logo", files={"file": ("x.exe", b"MZ")})
        self.assertEqual(bad.status_code, 400)
        fake = self.c.post("/api/logo", files={"file": ("x.png", b"not an image")})
        self.assertEqual(fake.status_code, 400)
        ok = self.c.post("/api/logo", files={"file": ("logo.jpg", LOGO.read_bytes())})
        self.assertEqual(ok.status_code, 200)
        self.assertRegex(ok.json()["colors"]["primary"], r"^#[0-9A-F]{6}$")

    def test_template_download(self):
        self.setup_school()
        r = self.c.get("/api/register/template")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content[:2] == b"PK")
        self.assertIn("Pupil List Template - Test School - 2026-2027.xlsx", r.headers.get("content-disposition", ""))
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["How to use", "Pupils"])
        self.assertEqual([wb["Pupils"].cell(1, c).value for c in range(1, 5)],
                         ["Student ID", "Student Name", "Class", "Arm"])

    def test_rebuild_keeps_scores_unless_forced(self):
        self.setup_school()
        again = self.c.post("/api/build", json={}).json()
        self.assertEqual((len(again["created"]), len(again["kept"])), (0, 3))
        forced = self.c.post("/api/build", json={"force": True}).json()
        self.assertEqual(len(forced["created"]), 3)


if __name__ == "__main__":
    unittest.main()
