"""v1.2 tests: file naming, one Word register per class, Excel template, Date Added, ZIP, migration."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from docx import Document
from openpyxl import Workbook, load_workbook

from httpx_free_client import TestClient
from magetech_report import broadsheet, naming, register, scaffold
from magetech_report.web.app import create_app


def cfg_dict(**over):
    cfg = {
        "school": {"name": "Bright Future Academy", "motto": "Knowledge and Discipline",
                   "address": "12 School Road, Kano", "phones": ["08012345678"]},
        "colors": {"primary": "#1F3A5F", "secondary": "#C9A227", "text": "#222222"},
        "academic": {"session": "2026/2027", "term": 2, "assessment_style": "two_ca",
                     "term_ends": "", "next_term_begins": ""},
        "staff": {"class_teacher": "Mrs Ade", "head_teacher": "Mr Bello"},
        "classes": [{"name": "JSS 1", "arms": ["A", "B"]}, {"name": "Prep 1", "arms": ["Upper"]}],
        "subjects": {"JSS 1": ["English", "Maths"], "Prep 1": ["Reading", "Number"]},
        "grading": [{"min": 70, "grade": "A", "remark": "Excellent"}, {"min": 0, "grade": "E", "remark": "Poor"}],
        "arm_capacity": 10,
    }
    cfg.update(over)
    return cfg


class NamingUnit(unittest.TestCase):
    def test_file_names_carry_school_class_and_session_term(self):
        cfg = cfg_dict()
        self.assertEqual(naming.tag(cfg), "2026-2027 Term 2")
        self.assertEqual(naming.master_name(cfg), "Student Register - Bright Future Academy - 2026-2027.xlsx")
        self.assertEqual(naming.workbook_name(cfg, "JSS 1", "A"),
                         "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx")
        self.assertEqual(naming.class_register_name(cfg, "JSS 1"),
                         "JSS 1 - Class Register - 2026-2027 Term 2.docx")
        self.assertEqual(naming.workbook_rel(cfg, "JSS 1", "B"),
                         "output/JSS 1/JSS 1 B - Report Card & Broadsheet - 2026-2027 Term 2.xlsx")
        self.assertEqual(naming.class_register_rel(cfg, "JSS 1"),
                         "output/JSS 1/JSS 1 - Class Register - 2026-2027 Term 2.docx")
        self.assertEqual(naming.template_filename(cfg), "Pupil List Template - Bright Future Academy - 2026-2027.xlsx")
        self.assertEqual(naming.pupil_list_filename(cfg), "Pupil List - Bright Future Academy - 2026-2027.xlsx")
        self.assertEqual(naming.zip_filename(cfg),
                         "Bright Future Academy - 2026-2027 Term 2 - Report Files.zip")
        self.assertEqual(naming.pdf_report_name(cfg, "JSS 1", "A", pupil_name="Ada Obi"),
                         "JSS 1 A - Report Card - Ada Obi - 2026-2027 Term 2.pdf")
        self.assertEqual(naming.pdf_broadsheet_name(cfg, "JSS 1", "A"),
                         "JSS 1 A - Broadsheet - 2026-2027 Term 2.pdf")
        self.assertEqual(naming.arm_for_workbook(cfg, naming.workbook_rel(cfg, "JSS 1", "B")), ("JSS 1", "B"))
        self.assertIsNone(naming.arm_for_workbook(cfg, "output/nope.xlsx"))

    def test_illegal_filename_characters_are_removed(self):
        cfg = cfg_dict()
        cfg["school"]["name"] = 'St. Mary/Boys: "A"*?'
        cfg["classes"] = [{"name": "JSS/1: A", "arms": ["A*B"]}]
        self.assertNotIn("/", naming.master_name(cfg))
        self.assertNotRegex(naming.master_name(cfg), r'[<>:"/\\|?*]')
        self.assertNotRegex(naming.workbook_name(cfg, "JSS/1: A", "A*B"), r'[<>:"/\\|?*]')
        self.assertNotIn(" / ", naming.zip_filename(cfg))


class WebBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        self.c = TestClient(create_app(self.ws, auth=False), base_url="http://127.0.0.1")
        self.cfg = cfg_dict()

    def tearDown(self):
        self._tmp.cleanup()

    def save_config(self, **over):
        cfg = cfg_dict(**over)
        r = self.c.post("/api/config", json=cfg)
        self.assertEqual(r.status_code, 200, r.text)
        self.cfg = cfg
        return r

    def build(self):
        r = self.c.post("/api/build", json={})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def state(self):
        r = self.c.get("/api/state")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def add_pupil(self, sid, name, cls, arm):
        r = self.c.post("/api/pupils", json={"id": sid, "name": name, "cls": cls, "arm": arm})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def output(self):
        return self.ws / "output"


class BuildAndState(WebBase):
    def test_build_response_and_state_shapes(self):
        self.save_config()
        res = self.build()
        self.assertEqual(len(res["created"]), 3)  # JSS 1 A/B + Prep 1 Upper workbooks
        self.assertEqual(len(res["registers"]), 2)  # one Word register per class
        self.assertEqual(res["master"], "output\\Student Register - Bright Future Academy - 2026-2027.xlsx")
        for key in ("created", "kept", "synced", "registers", "master", "unplaced"):
            self.assertIn(key, res)
        st = self.state()
        self.assertEqual(st["version"], "1.2.0")
        self.assertEqual(st["configured"], True)
        self.assertEqual(len(st["classes"]), 2)
        jss = next(c for c in st["classes"] if c["name"] == "JSS 1")
        self.assertEqual((jss["arms"], jss["workbook_count"], jss["workbooks"]), (["A", "B"], 2, 2))
        self.assertTrue(jss["register"].endswith("JSS 1 - Class Register - 2026-2027 Term 2.docx"))
        self.assertEqual(len(st["arms"]), 3)
        a = next(x for x in st["arms"] if x["class"] == "JSS 1" and x["arm"] == "A")
        self.assertTrue(a["workbook"].endswith("JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx"))
        self.assertEqual(a["class_register"], jss["register"])
        self.assertEqual(st["recent_pupils"], [])
        self.assertEqual(st["names"]["tag"], "2026-2027 Term 2")
        self.assertTrue(all(f["current"] for f in st["files"]))
        kinds = {f["kind"] for f in st["files"]}
        self.assertEqual(kinds, {"register", "workbook", "class_register"})
        # the real files exist on disk with these names
        self.assertTrue((self.output() / "JSS 1" / "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx").exists())
        self.assertTrue((self.output() / "JSS 1" / "JSS 1 - Class Register - 2026-2027 Term 2.docx").exists())

    def test_date_added_and_recent_pupils(self):
        self.save_config()
        self.build()
        self.add_pupil("P-2", "Bola Yusuf", "JSS 1", "B")
        self.add_pupil("P-1", "Ada Obi", "JSS 1", "A")
        st = self.state()
        self.assertEqual(st["pupils"], 2)
        self.assertEqual([p["id"] for p in st["recent_pupils"]], ["P-1", "P-2"])  # newest row first
        for p in st["recent_pupils"]:
            self.assertRegex(p["date_added"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(p["placed"])
        # updating a pupil keeps the original date
        first_date = next(p for p in st["recent_pupils"] if p["id"] == "P-2")["date_added"]
        self.add_pupil("P-2", "Bola Updated", "JSS 1", "B")
        pupils = self.c.get("/api/pupils").json()["pupils"]
        self.assertEqual(next(p for p in pupils if p["id"] == "P-2")["date_added"], first_date)
        self.assertEqual(next(p for p in pupils if p["id"] == "P-2")["name"], "BOLA UPDATED")
        # master sheet has the Date Added header
        m = load_workbook(self.output() / naming.master_name(self.cfg))["Register"]
        self.assertEqual([m.cell(4, c).value for c in range(1, 7)],
                         ["S/N", "Student ID", "Student Name", "Class", "Arm", "Date Added"])

    def test_unplaced_pupil_shows_up_in_state(self):
        self.save_config()
        self.build()
        self.add_pupil("P-1", "Ada Obi", "JSS 1", "A")
        master = self.output() / naming.master_name(self.cfg)
        m = load_workbook(master); ws = m["Register"]
        ws.cell(6, 2, "P-9"); ws.cell(6, 3, "ZED OUTSIDE"); ws.cell(6, 4, "Grade 9"); ws.cell(6, 5, "X")
        m.save(master)
        st = self.state()
        self.assertEqual(st["unplaced"], 1)
        z = next(p for p in st["recent_pupils"] if p["id"] == "P-9")
        self.assertFalse(z["placed"])


class ClassRegister(WebBase):
    def test_one_word_document_per_class_with_a_section_per_arm(self):
        self.save_config()
        self.build()
        self.add_pupil("P-101", "Ada Obi", "JSS 1", "A")
        self.add_pupil("P-102", "Bola Yusuf", "JSS 1", "A")
        self.add_pupil("P-103", "Chidi Eze", "JSS 1", "B")
        self.add_pupil("P-104", "Dan Musa", "Prep 1", "Upper")
        jss = self.output() / "JSS 1" / "JSS 1 - Class Register - 2026-2027 Term 2.docx"
        prep = self.output() / "Prep 1" / "Prep 1 - Class Register - 2026-2027 Term 2.docx"
        self.assertTrue(jss.exists() and prep.exists())
        self.assertEqual(sorted(p.name for p in self.output().rglob("*.docx")), sorted([jss.name, prep.name]))

        doc = Document(jss)
        body_text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("CLASS REGISTER", body_text)
        self.assertIn("JSS 1", body_text)
        self.assertIn("ARM A", body_text)
        self.assertIn("ARM B", body_text)
        self.assertIn("2 arms · 3 pupils", body_text)
        self.assertEqual(len(doc.tables), 4)  # 2 arms x (pupil table + signature table)
        heads = [[c.text for c in t.rows[0].cells] for t in doc.tables if len(t.columns) == 4]
        self.assertEqual(heads, [["S/N", "STUDENT ID", "STUDENT NAME", "CLASS"]] * 2)
        rows = [[c.text for c in r.cells] for t in doc.tables if len(t.columns) == 4 for r in t.rows[1:]]
        self.assertEqual(rows, [["1", "P-101", "ADA OBI", "JSS 1 A"], ["2", "P-102", "BOLA YUSUF", "JSS 1 A"],
                                ["1", "P-103", "CHIDI EZE", "JSS 1 B"]])
        self.assertEqual(doc.element.xml.count('w:type="page"'), 1)  # Arm B starts on page 2
        sig_text = "\n".join(c.text for t in doc.tables if len(t.columns) == 2 for r in t.rows for c in r.cells)
        self.assertEqual(sig_text.count("Class Teacher"), 2)
        self.assertEqual(sig_text.count("Head Teacher"), 2)
        footer_text = "\n".join(p.text for p in doc.sections[0].footer.paragraphs)
        self.assertIn("Page ", footer_text)
        self.assertIn("of ", footer_text)

        # single-arm class: one section, no page break, one signature block
        pdoc = Document(prep)
        ptext = "\n".join(p.text for p in pdoc.paragraphs)
        self.assertIn("ARM UPPER", ptext)
        self.assertIn("1 arm · 1 pupils", ptext)
        self.assertEqual(len(pdoc.tables), 2)
        self.assertEqual(pdoc.element.xml.count('w:type="page"'), 0)


class TemplateAndList(WebBase):
    def test_template_has_how_to_and_pupils_sheets_with_dropdowns(self):
        self.save_config()
        r = self.c.get("/api/register/template")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("Pupil List Template - Bright Future Academy - 2026-2027.xlsx",
                      r.headers.get("content-disposition", ""))
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["How to use", "Pupils"])
        how = wb["How to use"]
        text = "\n".join(str(c.value) for row in how.iter_rows() for c in row if c.value)
        self.assertIn("How to use this template", text)
        self.assertIn("EXAMPLE-001", text)
        ws = wb["Pupils"]
        self.assertEqual([ws.cell(1, c).value for c in range(1, 5)],
                         ["Student ID", "Student Name", "Class", "Arm"])
        self.assertTrue(any("JSS 1" in (dv.formula1 or "") for dv in ws.data_validations.dataValidation))
        self.assertTrue(any("Upper" in (dv.formula1 or "") for dv in ws.data_validations.dataValidation))
        self.assertGreaterEqual(len(ws.conditional_formatting), 1)
        self.assertEqual(ws.freeze_panes, "A2")

    def test_fill_template_import_and_download_current_list(self):
        self.save_config()
        self.build()
        r = self.c.get("/api/register/template")
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb["Pupils"]
        ws.cell(2, 1, "T-001"); ws.cell(2, 2, "Ada Obi"); ws.cell(2, 3, "JSS 1"); ws.cell(2, 4, "A")
        ws.cell(3, 1, "T-002"); ws.cell(3, 2, "Bola Yusuf"); ws.cell(3, 3, "Prep 1"); ws.cell(3, 4, "Upper")
        buf = io.BytesIO(); wb.save(buf)
        data = buf.getvalue()
        pv = self.c.post("/api/register/preview", files={"file": ("template.xlsx", data)}).json()
        # the 'How to use' EXAMPLE rows must never be imported
        self.assertEqual(pv["total"], 2)
        self.assertEqual(pv["ok"], 2)
        self.assertEqual([s["id"] for s in pv["sample"]], ["T-001", "T-002"])
        im = self.c.post("/api/register/import", files={"file": ("template.xlsx", data)}).json()
        self.assertEqual((im["added"], im["updated"]), (2, 0))
        self.assertTrue(any("JSS 1 - Class Register" in p for p in im["registers"]))
        # master register itself can also be uploaded again
        master_bytes = (self.output() / naming.master_name(self.cfg)).read_bytes()
        pv2 = self.c.post("/api/register/preview", files={"file": ("master.xlsx", master_bytes)}).json()
        self.assertEqual(pv2["ok"], 2)
        # current list export
        r = self.c.get("/api/register/export")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("Pupil List - Bright Future Academy - 2026-2027.xlsx", r.headers.get("content-disposition", ""))
        wb2 = load_workbook(io.BytesIO(r.content))
        ws2 = wb2["Pupils"]
        self.assertEqual([ws2.cell(1, c).value for c in range(1, 5)],
                         ["Student ID", "Student Name", "Class", "Arm"])
        self.assertEqual([[ws2.cell(rr, c).value for c in range(1, 5)] for rr in (2, 3)],
                         [["T-001", "ADA OBI", "JSS 1", "A"], ["T-002", "BOLA YUSUF", "Prep 1", "Upper"]])


class ZipDownload(WebBase):
    def test_download_all_zip_contains_master_workbooks_and_registers(self):
        self.save_config()
        self.build()
        self.add_pupil("P-1", "Ada Obi", "JSS 1", "A")
        r = self.c.get("/api/download/all")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.headers.get("content-type"), "application/zip")
        self.assertIn("Bright Future Academy - 2026-2027 Term 2 - Report Files.zip",
                      r.headers.get("content-disposition", ""))
        import zipfile
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = z.namelist()
        self.assertIn("Student Register - Bright Future Academy - 2026-2027.xlsx", names)
        self.assertIn("JSS 1/JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx", names)
        self.assertIn("JSS 1/JSS 1 B - Report Card & Broadsheet - 2026-2027 Term 2.xlsx", names)
        self.assertIn("Prep 1/Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx", names)
        self.assertIn("JSS 1/JSS 1 - Class Register - 2026-2027 Term 2.docx", names)
        self.assertIn("Prep 1/Prep 1 - Class Register - 2026-2027 Term 2.docx", names)
        self.assertEqual(len(names), 6)
        self.assertTrue(z.read(names[0])[:2] == b"PK")

    def test_empty_workspace_zip_is_a_clear_error(self):
        self.save_config()
        r = self.c.get("/api/download/all")
        self.assertEqual(r.status_code, 404)
        self.assertIn("Create the class files", r.json()["detail"])


class TermChange(WebBase):
    def test_new_term_makes_a_fresh_set_and_keeps_last_term(self):
        self.save_config()
        self.build()
        self.add_pupil("P-1", "Ada Obi", "JSS 1", "A")
        term2_wb = self.output() / "JSS 1" / "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx"
        marker = load_workbook(term2_wb); marker["Settings"]["B20"] = "TERM2-SCORE"; marker.save(term2_wb)
        self.save_config(academic={"session": "2026/2027", "term": 3, "assessment_style": "two_ca",
                                   "term_ends": "", "next_term_begins": ""})
        st = self.state()
        self.assertEqual(st["classes"][0]["register"], None)
        self.assertIsNone(next(a for a in st["arms"] if a["class"] == "JSS 1" and a["arm"] == "A")["workbook"])
        old = [f for f in st["files"] if f["name"] == term2_wb.name]
        self.assertEqual(old[0]["current"], False)
        sync = self.c.post("/api/sync", json={}).json()
        self.assertEqual(len(sync["missing"]), 3)
        self.assertEqual(sync["synced"], [])
        res = self.build()
        self.assertEqual(len(res["created"]), 3)
        self.assertTrue((self.output() / "JSS 1" / "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 3.xlsx").exists())
        self.assertTrue((self.output() / "JSS 1" / "JSS 1 - Class Register - 2026-2027 Term 3.docx").exists())
        # the old term's file and scores are untouched
        self.assertTrue(term2_wb.exists())
        self.assertEqual(load_workbook(term2_wb)["Settings"]["B20"].value, "TERM2-SCORE")
        st = self.state()
        t3 = next(a for a in st["arms"] if a["class"] == "JSS 1" and a["arm"] == "A")
        self.assertTrue(t3["workbook"].endswith("2026-2027 Term 3.xlsx"))
        self.assertEqual(t3["pupils"], 1)
        current = [f["name"] for f in st["files"] if f["current"]]
        self.assertTrue(any("Term 3.xlsx" in n for n in current))
        self.assertFalse(any("Term 2.xlsx" in n for n in current))


class Migration(WebBase):
    def _legacy_workspace(self):
        out = self.output()
        register.build_master(self.cfg, [], out / "Student_Register.xlsx")
        plan = scaffold.plan(self.cfg)
        old_folder, old_name = plan[0]  # JSS 1 A
        wb_path = out / old_folder / old_name
        broadsheet.build_arm_workbook(self.cfg, "JSS 1", "A", [], self.cfg["subjects"]["JSS 1"], wb_path)
        wb = load_workbook(wb_path); wb["Settings"]["B20"] = "OLD-SCORE"; wb.save(wb_path)
        (out / old_folder / old_name.replace(".xlsx", "_ClassRegister.docx")).write_bytes(b"old-doc")
        # a legacy per-arm register for the other arm too
        return out, wb_path

    def test_legacy_files_are_renamed_in_place_and_scores_kept(self):
        out, old_wb = self._legacy_workspace()
        self.assertEqual(self.c.post("/api/config", json=self.cfg).status_code, 200)
        st = self.state()  # state migrates too, before any build
        new_master = out / naming.master_name(self.cfg)
        new_wb = out / "JSS 1" / "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx"
        self.assertTrue(new_master.exists())
        self.assertTrue(new_wb.exists())
        self.assertFalse(old_wb.exists())
        self.assertFalse((out / "Student_Register.xlsx").exists())
        self.assertEqual(load_workbook(new_wb)["Settings"]["B20"].value, "OLD-SCORE")
        arm = next(a for a in st["arms"] if a["class"] == "JSS 1" and a["arm"] == "A")
        self.assertTrue(arm["workbook"].endswith("JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx"))
        res = self.build()
        self.assertEqual((len(res["created"]), len(res["kept"])), (2, 1))  # only the missing arms built
        self.assertEqual(load_workbook(new_wb)["Settings"]["B20"].value, "OLD-SCORE")
        self.assertFalse((out / "JSS 1" / "JSS1A_ClassRegister.docx").exists())
        self.assertTrue((out / "JSS 1" / "JSS 1 - Class Register - 2026-2027 Term 2.docx").exists())


class PdfNaming(WebBase):
    def test_pdf_names_and_one_pupil_report_only(self):
        from unittest import mock
        import magetech_report.web.app as app_mod

        self.save_config()
        self.build()
        self.add_pupil("P-1", "Ada Obi", "JSS 1", "A")
        wb = next(f for f in self.state()["files"] if f["kind"] == "workbook" and "JSS 1 A" in f["name"])
        calls = []

        def fake_print_pdf(workbook, out_dir, sheets=("Report", "Broadsheet"), pupil_id=None, out_name=None):
            calls.append({"sheets": tuple(sheets), "pupil_id": pupil_id, "out_name": out_name})
            out = Path(out_dir) / out_name
            out.write_bytes(b"%PDF-1.4")
            return out

        with mock.patch("shutil.which", return_value="soffice"), \
                mock.patch.object(app_mod.export, "print_pdf", side_effect=fake_print_pdf):
            r = self.c.post("/api/pdf", json={"workbook": wb["path"], "pupil_id": "P-1"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(calls[-1]["sheets"], ("Report",))
            self.assertEqual(calls[-1]["out_name"], "JSS 1 A - Report Card - ADA OBI - 2026-2027 Term 2.pdf")
            self.assertEqual(r.json()["name"], "JSS 1 A - Report Card - ADA OBI - 2026-2027 Term 2.pdf")
            r2 = self.c.post("/api/pdf", json={"workbook": wb["path"]})
            self.assertEqual(r2.status_code, 200, r2.text)
            self.assertIsNone(calls[-1]["pupil_id"])
            self.assertEqual(calls[-1]["out_name"], "JSS 1 A - Report Card & Broadsheet - 2026-2027 Term 2.pdf")
            # the master register is not a class workbook
            master = next(f for f in self.state()["files"] if f["kind"] == "register")
            r3 = self.c.post("/api/pdf", json={"workbook": master["path"]})
            self.assertEqual(r3.status_code, 400)


class LogoRetry(unittest.TestCase):
    def test_logo_replace_is_retried_when_the_file_is_briefly_locked(self):
        from unittest import mock
        from PIL import Image
        from magetech_report import logo as logo_mod

        buf = io.BytesIO()
        Image.new("RGB", (40, 40), (1, 2, 3)).save(buf, format="PNG")
        with tempfile.TemporaryDirectory() as d:
            assets = Path(d) / "assets"
            assets.mkdir()
            real_replace = os.replace
            calls = {"n": 0}

            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise PermissionError(13, "file in use", str(dst))
                return real_replace(src, dst)

            with mock.patch.object(logo_mod.os, "replace", side_effect=flaky):
                info = logo_mod.ingest(buf.getvalue(), assets)
            self.assertEqual(info["path"], "assets/logo.png")
            self.assertTrue((assets / "logo.png").exists())
            self.assertGreaterEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
