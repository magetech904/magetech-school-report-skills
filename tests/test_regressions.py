"""Regression tests for the reported web-app bugs (see the fix brief / task-3).

Every test is written against the *fixed* contract, not against today's code, so
each one documents the bug it guards.  The three biggest user complaints were
"difficult to upload a logo" and "after filling the info it does not generate the
report files"; these tests reproduce those paths through the real HTTP API.

Run through ``.tmp/run_unittest.py`` (it patches ``tempfile.mkdtemp`` because the
sandbox denies writes inside mkdtemp dirs).
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook
from PIL import Image

from httpx_free_client import TestClient
from magetech_report.web.app import create_app

GRADING = [
    {"min": 0, "grade": "E", "remark": "Poor"},
    {"min": 50, "grade": "C", "remark": "Good"},
    {"min": 70, "grade": "A", "remark": "Excellent"},
]

HEX = r"^#[0-9A-Fa-f]{6}$"


def config_payload(**over):
    """A small valid school config: one class, one arm (keeps build tests fast)."""
    body = {
        "school": {"name": "Test School", "motto": "Work", "address": "1 Road",
                   "phones": ["0800 000 0000"]},
        "colors": {"primary": "#112233", "secondary": "#AA7733", "text": "#222222"},
        "academic": {"session": "2026/2027", "term": 2, "assessment_style": "two_ca",
                     "term_ends": "", "next_term_begins": ""},
        "staff": {"class_teacher": "", "head_teacher": ""},
        "classes": [{"name": "Prep 1", "arms": ["Upper"]}],
        "subjects": {"Prep 1": ["Reading", "Number Work"]},
        "grading": [dict(g) for g in GRADING],
        "arm_capacity": 10,
    }
    body.update(over)
    return body


def image_bytes(fmt="PNG", size=(320, 320), mode="RGB", color=(30, 90, 160), **save):
    if mode == "CMYK":
        im = Image.new("CMYK", size, (0, 100, 100, 0))
    elif mode == "RGBA":
        im = Image.new("RGBA", size, color + (255,))
    else:
        im = Image.new(mode, size, color)
    buf = io.BytesIO()
    im.save(buf, format=fmt, **save)
    return buf.getvalue()


def _app_module():
    import magetech_report.web.app as app_mod
    return app_mod


@contextlib.contextmanager
def patch_build_real(exc):
    """Make the build fail whichever import style the app uses for pipeline.build_real."""
    import magetech_report.pipeline as pipeline_mod

    app_mod = _app_module()
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(pipeline_mod, "build_real", side_effect=exc))
        if hasattr(app_mod, "build_real"):
            stack.enter_context(mock.patch.object(app_mod, "build_real", side_effect=exc))
        yield


@contextlib.contextmanager
def patch_sync_all(exc):
    import magetech_report.pipeline as pipeline_mod

    app_mod = _app_module()
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(pipeline_mod, "sync_all", side_effect=exc))
        if hasattr(app_mod, "sync_all"):
            stack.enter_context(mock.patch.object(app_mod, "sync_all", side_effect=exc))
        yield


class WebBase(unittest.TestCase):
    """One fresh, writable workspace per test."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        self.c = TestClient(create_app(self.ws, auth=False), base_url="http://127.0.0.1")

    def tearDown(self):
        self._tmp.cleanup()

    # -- helpers ---------------------------------------------------------
    def save_config(self, **over):
        r = self.c.post("/api/config", json=config_payload(**over))
        self.assertEqual(r.status_code, 200, r.text)
        return r

    def build(self, force=False):
        return self.c.post("/api/build", json={"force": True} if force else {})

    def state(self):
        r = self.c.get("/api/state")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def upload_logo(self, filename, data):
        return self.c.post("/api/logo", files={"file": (filename, data)})

    def saved_config(self):
        return json.loads((self.ws / "school.config.json").read_text(encoding="utf-8"))

    def assets(self):
        return sorted(p.name for p in (self.ws / "assets").iterdir())

    def download(self, rel):
        r = self.c.get("/api/download", params={"path": rel})
        self.assertEqual(r.status_code, 200, r.text)
        return r.content

    def first_built_workbook(self, build_response):
        res = build_response.json()
        made = [p for p in res.get("created", [])
                if p.endswith(".xlsx") and not p.endswith("Student_Register.xlsx")]
        self.assertTrue(made, "build did not create an arm workbook: {}".format(res))
        return load_workbook(io.BytesIO(self.download(made[0])))


class LogoNormalisation(WebBase):
    """B1/B2: every picture format is normalised to a plain RGB PNG."""

    def test_cmyk_jpeg_logo_builds_reports_with_logo(self):
        # Old code: /api/logo stored the raw CMYK JPEG, then POST /api/build died with
        # docx.image.exceptions.UnrecognizedImageError -> generic 500, no files.
        r = self.upload_logo("crest.jpg", image_bytes("JPEG", mode="CMYK"))
        self.assertEqual(r.status_code, 200, r.text)
        self.save_config()
        r = self.build()
        self.assertEqual(r.status_code, 200, r.text)
        wb = self.first_built_workbook(r)
        self.assertEqual(len(wb["Report"]._images), 1,
                         "the normalised CMYK logo must be embedded in the Report sheet")

    def test_uploaded_logo_is_stored_as_rgb_png(self):
        r = self.upload_logo("crest.jpg", image_bytes("JPEG", mode="CMYK"))
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body.get("ok", True))
        self.assertEqual(body.get("path"), "assets/logo.png")
        self.assertRegex(body.get("colors", {}).get("primary", ""), HEX)
        self.assertRegex(body.get("colors", {}).get("secondary", ""), HEX)
        self.assertGreater(body.get("width", 0), 0)
        self.assertGreater(body.get("height", 0), 0)
        png = self.ws / "assets" / "logo.png"
        self.assertTrue(png.is_file(), "assets: {}".format(self.assets()))
        with Image.open(png) as im:
            self.assertEqual((im.format, im.mode), ("PNG", "RGB"))
        # GET /api/logo must serve the normalised PNG, not the original CMYK bytes.
        g = self.c.get("/api/logo")
        self.assertEqual(g.status_code, 200)
        with Image.open(io.BytesIO(g.content)) as served:
            self.assertEqual((served.format, served.mode), ("PNG", "RGB"))
        # Saving the config points school.logo_path at the real file.
        self.save_config()
        self.assertEqual(self.saved_config()["school"].get("logo_path"), "assets/logo.png")

    def test_webp_and_bmp_logos_are_accepted(self):
        for fmt, filename in (("WEBP", "crest.webp"), ("BMP", "crest.bmp")):
            with self.subTest(fmt=fmt):
                r = self.upload_logo(filename, image_bytes(fmt))
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(r.json().get("path"), "assets/logo.png")
                png = self.ws / "assets" / "logo.png"
                self.assertTrue(png.is_file(), "assets: {}".format(self.assets()))
                # Close the handle: on Windows an open image locks the file and the next
                # upload cannot replace it (which would be a test bug, not an app bug).
                with Image.open(png) as im:
                    self.assertEqual((im.format, im.mode), ("PNG", "RGB"))

    def test_large_phone_photo_is_downscaled_then_builds(self):
        # Old code stored the 4000x3000 JPEG untouched (and refused it above 3 MB);
        # it must become a <=1200px RGB PNG and still build.
        r = self.upload_logo("holiday.jpg", image_bytes("JPEG", size=(4000, 3000), quality=85))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("path"), "assets/logo.png")
        self.assertEqual(self.assets(), ["logo.png"])
        with Image.open(self.ws / "assets" / "logo.png") as im:
            self.assertEqual(im.format, "PNG")
            self.assertLessEqual(max(im.size), 1200, im.size)
            self.assertGreater(min(im.size), 1)
        self.save_config()
        r = self.build()
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(self.first_built_workbook(r)["Report"]._images), 1)

    def test_logo_size_limit_is_ten_megabytes(self):
        # Old code: 3 MB cap -> a 4 MB photo was rejected with 413.
        four_mb = image_bytes("PNG") + b"\0" * (4 * 1024 * 1024)
        r = self.upload_logo("big.png", four_mb)
        self.assertEqual(r.status_code, 200, r.text)

        eleven_mb = image_bytes("PNG") + b"\0" * (11 * 1024 * 1024)
        r = self.upload_logo("huge.png", eleven_mb)
        self.assertEqual(r.status_code, 413, r.text)

    def test_corrupt_image_is_rejected_with_plain_message(self):
        r = self.upload_logo("not-a-picture.png", b"this is definitely not an image")
        self.assertEqual(r.status_code, 400, r.text)
        body = r.json()
        detail = str(body.get("detail", ""))
        self.assertTrue(detail, body)
        for leak in ("Traceback", "Errno", "C:\\"):
            self.assertNotIn(leak, detail)
        self.assertEqual(self.assets(), [])


class StaleLogo(WebBase):
    """B3: a stale school.logo_path must not silently drop the logo."""

    def test_build_finds_logo_when_config_path_is_stale(self):
        r = self.upload_logo("crest.png", image_bytes("PNG"))
        self.assertEqual(r.status_code, 200, r.text)
        self.save_config()
        cfg = self.saved_config()
        cfg["school"]["logo_path"] = "assets/logo.jpg"  # file does not exist any more
        (self.ws / "school.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertEqual(self.assets(), ["logo.png"])

        r = self.build()
        self.assertEqual(r.status_code, 200, r.text)
        wb = self.first_built_workbook(r)
        self.assertEqual(len(wb["Report"]._images), 1,
                         "the logo on disk must be embedded even when the config path is stale")


class TemplateBytes(WebBase):
    """B4: GET /api/register/template must not need a writable temp dir."""

    def test_template_is_returned_without_a_writable_temp_dir(self):
        self.save_config()
        # Old code built the file with tempfile.mkdtemp() and returned a FileResponse,
        # which 500s when the temp dir is not writable (sandboxes, locked-down PCs).
        with mock.patch("tempfile.mkdtemp", side_effect=PermissionError("temp dir is read-only")):
            r = self.c.get("/api/register/template")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.content[:2], b"PK", "response must be an xlsx (zip) file")
        disposition = r.headers.get("content-disposition", "")
        self.assertIn("attachment", disposition.lower())
        self.assertIn("Pupil List Template - Test School - 2026-2027.xlsx", disposition)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["How to use", "Pupils"])
        self.assertEqual([wb["Pupils"].cell(1, c).value for c in range(1, 5)],
                         ["Student ID", "Student Name", "Class", "Arm"])


class BuildErrors(WebBase):
    """B6/B7: failures get actionable messages, never raw errno/paths or a bare generic 500."""

    def assert_no_internals(self, r):
        text = r.text
        for leak in ("Traceback", "[Errno", "Errno "):
            self.assertNotIn(leak, text)
        body = r.json()
        detail = body.get("detail") or body.get("error") or ""
        self.assertIsInstance(detail, str)
        self.assertTrue(detail.strip(), body)
        return detail

    def test_write_failure_is_friendly_not_generic(self):
        self.save_config()
        with patch_build_real(PermissionError(13, "Permission denied", "/srv/school/output")):
            r = self.build()
        self.assertGreaterEqual(r.status_code, 400, r.text)
        detail = self.assert_no_internals(r)
        self.assertNotIn("Something went wrong", detail)
        # actionable: it should say what the school can check, not "try again" alone
        self.assertTrue(len(detail) > 20, detail)

    def test_os_error_message_is_not_echoed(self):
        self.save_config()
        secret = "C:\\secret\\school\\output\\Grade1A.xlsx"
        with patch_build_real(FileNotFoundError(2, "No such file or directory", secret)):
            r = self.build()
        self.assertGreaterEqual(r.status_code, 400, r.text)
        detail = self.assert_no_internals(r)
        self.assertNotIn("secret", detail)
        self.assertNotIn("No such file or directory", detail)

    def test_value_error_is_reported_plainly(self):
        self.save_config()
        with patch_build_real(ValueError("The grading scale must go from the highest score down to 0.")):
            r = self.build()
        self.assertGreaterEqual(r.status_code, 400, r.text)
        detail = self.assert_no_internals(r)
        self.assertNotIn("Something went wrong", detail)

    def test_sync_failure_is_also_friendly(self):
        self.save_config()
        self.build()  # a workbook must exist before sync has something to do
        # a pupil keeps the register non-empty, so /api/sync really runs the engine
        r = self.c.post("/api/pupils", json={"id": "P1", "name": "Ada One", "cls": "Prep 1", "arm": "Upper"})
        self.assertEqual(r.status_code, 200, r.text)
        with patch_sync_all(PermissionError(13, "Permission denied", "/srv/school/output")):
            r = self.c.post("/api/sync", json={})
        self.assertGreaterEqual(r.status_code, 400, r.text)
        detail = self.assert_no_internals(r)
        self.assertNotIn("Something went wrong", detail)


class StateResilience(WebBase):
    """B6: GET /api/state must never take the whole page down."""

    def assert_state_is_sane(self, state):
        self.assertIn("configured", state)
        self.assertIsInstance(state.get("arms"), list)
        self.assertIsInstance(state.get("files"), list)
        for key in ("version", "workspace", "config", "has_logo", "pupils", "per_arm",
                    "unplaced", "can_print_pdf", "default_grading"):
            self.assertIn(key, state)

    def test_corrupt_config_file_does_not_500(self):
        (self.ws / "school.config.json").write_text("{this is not json", encoding="utf-8")
        r = self.c.get("/api/state")
        self.assertEqual(r.status_code, 200, r.text)
        state = r.json()
        self.assert_state_is_sane(state)
        self.assertTrue(state.get("configured") is False or state.get("warning"), state)

    def test_partial_config_does_not_500(self):
        (self.ws / "school.config.json").write_text(json.dumps({"school": {"name": "X"}}),
                                                   encoding="utf-8")
        r = self.c.get("/api/state")
        self.assertEqual(r.status_code, 200, r.text)
        state = r.json()
        self.assert_state_is_sane(state)
        self.assertTrue(state.get("configured") is False or state.get("warning"), state)


class ConfigValidation(WebBase):
    """B6: junk in the wizard must come back as plain 422 messages, never a 500."""

    def assert_friendly_422(self, r, *keywords):
        self.assertEqual(r.status_code, 422, r.text)
        body = r.json()
        errors = body.get("errors")
        self.assertIsInstance(errors, list, body)
        self.assertTrue(errors, body)
        for message in errors:
            self.assertIsInstance(message, str)
            for leak in ("invalid literal", "Traceback", "Errno", "C:\\"):
                self.assertNotIn(leak, message)
        joined = " ".join(errors).lower()
        self.assertTrue(any(k in joined for k in keywords),
                        "no action in {!r}".format(errors))
        return errors

    def test_arm_capacity_not_a_number(self):
        r = self.c.post("/api/config", json=config_payload(arm_capacity="abc"))
        self.assert_friendly_422(r, "capacity", "number", "whole")

    def test_arm_capacity_out_of_range(self):
        r = self.c.post("/api/config", json=config_payload(arm_capacity=500))
        self.assert_friendly_422(r, "capacity", "number", "200")

    def test_class_name_without_letters_or_digits(self):
        r = self.c.post("/api/config", json=config_payload(
            classes=[{"name": "***", "arms": ["A"]}], subjects={"***": ["Reading"]}))
        self.assert_friendly_422(r, "class", "name", "letters", "digits")

    def test_arm_name_too_long(self):
        r = self.c.post("/api/config", json=config_payload(
            classes=[{"name": "Prep 1", "arms": ["Upper" * 12]}]))
        self.assert_friendly_422(r, "arm", "name", "40", "characters")

    def test_grading_min_not_a_number(self):
        grading = [dict(g) for g in GRADING]
        grading[0]["min"] = "x"
        r = self.c.post("/api/config", json=config_payload(grading=grading))
        self.assert_friendly_422(r, "grading", "number", "minimum")

    def test_grading_min_out_of_range(self):
        # 150 is already sorted first, so only the new 0..100 range check can reject it.
        grading = [
            {"min": 150, "grade": "A", "remark": "Excellent"},
            {"min": 70, "grade": "B", "remark": "Very Good"},
            {"min": 50, "grade": "C", "remark": "Good"},
            {"min": 0, "grade": "E", "remark": "Poor"},
        ]
        r = self.c.post("/api/config", json=config_payload(grading=grading))
        self.assert_friendly_422(r, "grading", "number", "100", "score")

    def test_duplicate_arm_name_is_plain(self):
        r = self.c.post("/api/config", json=config_payload(
            classes=[{"name": "Prep 1", "arms": ["A", "A"]}]))
        self.assert_friendly_422(r, "repeat", "duplicate", "arm")


class BuildShape(WebBase):
    """B8: empty register -> no redundant sync, but the response shape is unchanged."""

    def test_empty_register_build_skips_sync_all(self):
        self.save_config()
        # Old code always ran sync_all after build_real; with an empty register it does
        # all the work twice. The contract says skip it, keeping the response shape.
        with patch_sync_all(AssertionError("sync_all must be skipped when the register is empty")):
            r = self.build()
        self.assertEqual(r.status_code, 200, r.text)
        res = r.json()
        for key in ("created", "kept", "synced", "unplaced"):
            self.assertIn(key, res)
        self.assertEqual(len(res["created"]), 1)
        self.assertEqual(res["kept"], [])
        self.assertEqual(res["unplaced"], [])
        self.assertTrue(all(entry.get("pupils", 0) == 0 for entry in res["synced"]), res)
        self.assertEqual(self.state()["pupils"], 0)


class RemoveLogo(WebBase):
    """New DELETE /api/logo: lets the school replace/remove the logo cleanly."""

    def test_delete_logo_clears_has_logo(self):
        r = self.upload_logo("crest.png", image_bytes("PNG"))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(self.state()["has_logo"])
        r = self.c.delete("/api/logo")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json().get("ok", True))
        self.assertFalse(self.state()["has_logo"])
        self.assertEqual(self.assets(), [])


class UiContract(unittest.TestCase):
    """B2/B5: the single-file UI must actually expose the new logo + recovery controls."""

    @classmethod
    def setUpClass(cls):
        import magetech_report.web.app as app_mod
        cls.html = (Path(app_mod.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
        cls.flat = " ".join(cls.html.lower().split())  # whitespace-insensitive copy

    def test_logo_control_mentions_formats_drag_drop_and_ten_mb(self):
        self.assertIn("school logo", self.flat)
        self.assertIn("10 mb", self.flat)
        self.assertIn("drop", self.flat)
        for fmt in ("png", "jpg", "webp", "gif"):
            self.assertIn(fmt, self.flat)

    def test_logo_upload_confirmation_and_recovery_card_exist(self):
        self.assertIn("logo added", self.flat)
        self.assertIn("create the class files", self.flat)
        self.assertIn("creating your files", self.flat)

    def test_no_forbidden_frontend_dependencies(self):
        for needle in ("http://", "https://cdn", "unpkg", "googleapis", "jsdelivr"):
            self.assertNotIn(needle, self.html)


if __name__ == "__main__":
    unittest.main()
