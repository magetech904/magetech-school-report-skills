import json, tempfile, unittest
from pathlib import Path
from magetech_report import config, naming, scaffold, terms

EX = Path(__file__).resolve().parent.parent / "examples" / "school.config.example.json"


class Terms(unittest.TestCase):
    def test_first_term_single_ca(self):
        self.assertEqual([c.max_marks for c in terms.components(1)], [40, 60])
        self.assertEqual(terms.rows_per_subject(1), 3)

    def test_later_terms_two_cas(self):
        for t in (2, 3):
            self.assertEqual([c.max_marks for c in terms.components(t)], [20, 20, 60])
            self.assertEqual(terms.total_max(t), 100)
            self.assertEqual(terms.rows_per_subject(t), 4)

    def test_bad_term(self):
        with self.assertRaises(ValueError):
            terms.components(4)


class Config(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load(EX)

    def test_example_valid_with_placeholders(self):
        self.assertEqual(config.validate(self.cfg, allow_placeholders=True), [])

    def test_placeholders_flagged(self):
        self.assertTrue(any("REPLACE_WITH" in e for e in config.validate(self.cfg)))

    def test_bad_color_and_term(self):
        self.cfg["colors"]["primary"] = "blue"
        self.cfg["academic"]["term"] = 5
        errs = config.validate(self.cfg, allow_placeholders=True)
        self.assertEqual(len(errs), 2)

    def test_duplicate_arm(self):
        self.cfg["classes"][0]["arms"] = ["A", "a"]
        self.assertTrue(config.validate(self.cfg, allow_placeholders=True))


class Scaffold(unittest.TestCase):
    def test_plan(self):
        cfg = config.load(EX)
        self.assertEqual(scaffold.plan(cfg), [("Grade 1", "Grade1A.xlsx"), ("Grade 1", "Grade1B.xlsx"), ("Grade 2", "Grade2A.xlsx")])

    def test_create(self):
        with tempfile.TemporaryDirectory() as d:
            scaffold.create_folders(config.load(EX), d)
            self.assertTrue((Path(d) / "Grade 1").is_dir() and (Path(d) / "Grade 2").is_dir())



class Intake(unittest.TestCase):
    def test_empty_config_asks_everything(self):
        from magetech_report import intake
        self.assertEqual(len(intake.missing({})), len(intake.QUESTIONS))

    def test_example_still_has_gaps(self):
        from magetech_report import intake
        fields = [g["field"] for g in intake.missing(config.load(EX))]
        self.assertIn("school.name", fields)
        self.assertIn("subjects", fields)

    def test_complete_config(self):
        from magetech_report import intake
        cfg = config.load(EX)
        cfg["school"].update(name="X", motto="Y", logo_path="a.png", address="Z", phones=["1"])
        cfg["subjects"] = {"Grade 1": ["Maths"], "Grade 2": ["Maths"]}
        cfg["report_reference_image"] = "ref.png"
        self.assertEqual(intake.missing(cfg), [])



class Build(unittest.TestCase):
    def test_build_and_sync(self):
        import json
        from openpyxl import load_workbook
        from magetech_report import pipeline, register
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        cfg = config.load(demo)
        with tempfile.TemporaryDirectory() as d:
            made = pipeline.build_all(cfg, d, with_demo_scores=True, base=demo.parent)
            wb = load_workbook(made[0])
            self.assertEqual(wb.sheetnames[0], "Report")
            self.assertEqual(wb["Broadsheet"]["B8"].value, "2nd CA")
            master = Path(d) / naming.master_name(cfg)
            students = register.read_master(master)
            self.assertEqual(len(students), 15)
            m = load_workbook(master); ws = m["Register"]
            ws.cell(20, 2, "DEMO-999"); ws.cell(20, 3, "NEW PUPIL"); ws.cell(20, 4, "Prep 1"); ws.cell(20, 5, "Upper")
            m.save(master)
            n = register.sync_arm_workbook(master, made[0], "Prep 1", "Upper", cfg["arm_capacity"])
            self.assertEqual(n, 16)
            self.assertEqual(load_workbook(made[0])["Register"]["C20"].value, "NEW PUPIL")



class Layout(unittest.TestCase):
    def test_header_centered(self):
        from openpyxl import load_workbook
        from magetech_report import pipeline
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        with tempfile.TemporaryDirectory() as d:
            made = pipeline.build_all(config.load(demo), d, with_demo_scores=True, base=demo.parent)
            ws = load_workbook(made[0])["Report"]
            merged = {str(m) for m in ws.merged_cells.ranges}
            for r in ("A2:H2", "A3:H3", "A4:H4", "A5:H5"):
                self.assertIn(r, merged)
            self.assertEqual(len(ws._images), 1)
            self.assertTrue(ws.print_options.horizontalCentered)



class FreshOutput(unittest.TestCase):
    def test_build_into_missing_folder(self):
        from magetech_report import pipeline
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        with tempfile.TemporaryDirectory() as d:
            made = pipeline.build_all(config.load(demo), Path(d) / "not" / "there", with_demo_scores=True, base=demo.parent)
            self.assertTrue(made[0].exists())



class Style(unittest.TestCase):
    def test_styles(self):
        self.assertEqual([c.max_marks for c in terms.components(2, "one_ca")], [40, 60])
        self.assertEqual([c.max_marks for c in terms.components(1, "two_ca")], [20, 20, 60])
        self.assertEqual([c.max_marks for c in terms.components(1, "auto")], [40, 60])
        with self.assertRaises(ValueError):
            terms.components(1, "three_ca")

    def test_intake_asks_style(self):
        from magetech_report import intake
        cfg = config.load(EX); cfg["academic"].pop("assessment_style", None)
        self.assertIn("academic.assessment_style", [g["field"] for g in intake.missing(cfg)])

    def test_one_ca_workbook_two_term(self):
        from openpyxl import load_workbook
        from magetech_report import pipeline
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        cfg = config.load(demo); cfg["academic"]["assessment_style"] = "one_ca"
        with tempfile.TemporaryDirectory() as d:
            made = pipeline.build_all(cfg, d, with_demo_scores=True, base=demo.parent)
            b = load_workbook(made[0])["Broadsheet"]
            self.assertEqual([(b.cell(r, 2).value, b.cell(r, 3).value) for r in (7, 8, 9)], [("CA", 40), ("Exam", 60), ("Total", 100)])


class RealFlow(unittest.TestCase):
    """Empty register first, pupils added later, sync picks them up."""
    def test_empty_build_then_sync(self):
        from openpyxl import load_workbook
        from magetech_report import pipeline, register
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        cfg = config.load(demo)
        with tempfile.TemporaryDirectory() as d:
            created, skipped = pipeline.build_real(cfg, d, demo.parent)
            self.assertEqual(len(created), 1)
            master_file = Path(d) / naming.master_name(cfg)
            self.assertEqual(register.read_master(master_file), [])
            m = load_workbook(master_file); ws = m["Register"]
            for i, (sid, nm, c, a) in enumerate([("T-1", "TEST ONE", "Prep 1", "Upper"), ("T-2", "TEST TWO", "Prep 9", "Z")]):
                ws.cell(5 + i, 2, sid); ws.cell(5 + i, 3, nm); ws.cell(5 + i, 4, c); ws.cell(5 + i, 5, a)
            m.save(master_file)
            res = pipeline.sync_all(cfg, d, demo.parent)
            self.assertEqual(res["synced"][0][1], 1)
            self.assertEqual([s["id"] for s in res["unassigned"]], ["T-2"])
            wb = load_workbook(created[0])
            self.assertEqual(wb["Register"]["C5"].value, "TEST ONE")
            self.assertEqual(len(wb["Report"]._images), 1)
            # rebuilding must not overwrite an existing workbook
            created2, skipped2 = pipeline.build_real(cfg, d, demo.parent)
            self.assertEqual((len(created2), len(skipped2)), (0, 1))

    def test_duplicate_ids_blocked(self):
        from openpyxl import load_workbook
        from magetech_report import pipeline
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        cfg = config.load(demo)
        with tempfile.TemporaryDirectory() as d:
            pipeline.build_real(cfg, d, demo.parent)
            master_file = Path(d) / naming.master_name(cfg)
            m = load_workbook(master_file); ws = m["Register"]
            for r in (5, 6):
                ws.cell(r, 2, "DUP"); ws.cell(r, 3, f"P{r}"); ws.cell(r, 4, "Prep 1"); ws.cell(r, 5, "Upper")
            m.save(master_file)
            with self.assertRaises(ValueError):
                pipeline.sync_all(cfg, d, demo.parent)


class Pdf(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("soffice"), "LibreOffice not installed")
    def test_print_pdf_report_and_broadsheet_only(self):
        import subprocess
        from magetech_report import export, pipeline
        demo = Path(__file__).resolve().parent.parent / "examples" / "fmis-demo.config.json"
        with tempfile.TemporaryDirectory() as d:
            made = pipeline.build_all(config.load(demo), d, with_demo_scores=True, base=demo.parent)
            pdf = export.print_pdf(made[0], Path(d) / "pdf", sheets=("Report",), pupil_id="DEMO-103",
                                   out_name="Prep 1 Upper - Report Card - TANKO RUKAYYA - 2026-2027 Term 2.pdf")
            self.assertEqual(pdf.name, "Prep 1 Upper - Report Card - TANKO RUKAYYA - 2026-2027 Term 2.pdf")
            info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
            self.assertIn("Pages:           1", info)
            txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
            self.assertIn("DEMO-103", txt)


if __name__ == "__main__":
    unittest.main()
