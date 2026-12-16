"""Vercel hosting tests: workspace mirrored to a private Blob store between requests.

A fake in-memory Blob module stands in for Vercel Blob, so the pull/run/push cycle and the
shared password are tested without a Vercel account or network.
"""
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from httpx_free_client import TestClient
from magetech_report.web.cloud import create_vercel_app

PASSWORD = "school-pass-123"
LOGO = Path(__file__).resolve().parent.parent / "examples" / "assets" / "fmis_logo.jpg"


def config_payload():
    return {
        "school": {"name": "Cloud Test School", "motto": "Work", "address": "1 Road", "phones": ["0800"]},
        "colors": {"primary": "#112233", "secondary": "#AA7733", "text": "#222222"},
        "academic": {"session": "2026/2027", "term": 2, "assessment_style": "two_ca", "term_ends": "", "next_term_begins": ""},
        "staff": {"class_teacher": "", "head_teacher": ""},
        "classes": [{"name": "Grade 1", "arms": ["A"]}],
        "subjects": {"Grade 1": ["English", "Maths"]},
        "grading": [{"min": 70, "grade": "A", "remark": "Excellent"}, {"min": 0, "grade": "E", "remark": "Poor"}],
        "arm_capacity": 10,
    }


def cookie_of(response):
    raw = response.headers.get("set-cookie", "")
    return raw.split(";")[0] if raw else ""


class FakeBlob:
    """The small async subset of vercel.blob used by web/cloud.py."""

    def __init__(self):
        self.items = {}
        self.puts = 0
        self.deletes = 0
        self.fail_get = False
        self.fail_put = False

    async def query_blobs(self, prefix=None, **kw):
        for name in sorted(self.items):
            if prefix is None or name.startswith(prefix):
                yield SimpleNamespace(pathname=name, size=len(self.items[name]), etag="e", uploaded_at=None)

    async def get_blob(self, pathname, access=None, **kw):
        if self.fail_get:
            raise RuntimeError("blob store unavailable")
        if pathname not in self.items:
            raise KeyError(pathname)
        return SimpleNamespace(body=self.items[pathname], metadata=SimpleNamespace(content_type="application/octet-stream"))

    async def put_blob(self, pathname, body, access=None, allow_overwrite=False, content_type=None, cache_control_max_age=None, **kw):
        if self.fail_put:
            raise RuntimeError("blob store unavailable")
        if access != "private":
            raise AssertionError("pupil data must only be stored in the private blob store")
        if pathname in self.items and not allow_overwrite:
            raise RuntimeError("blob exists")
        self.items[pathname] = bytes(body)
        self.puts += 1
        return SimpleNamespace(pathname=pathname, url="https://blob.invalid", etag="e")

    async def delete_blob(self, pathnames, **kw):
        if isinstance(pathnames, str):
            pathnames = [pathnames]
        for name in pathnames:
            self.items.pop(name, None)
            self.deletes += 1


class CloudBase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.pop(k, None) for k in ("MAGETECH_AUTH", "MAGETECH_WEB_PASSWORD")}
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.blob = FakeBlob()
        self._n = 0

    def tearDown(self):
        self._tmp.cleanup()
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def new_instance(self, password=True):
        """A fresh serverless instance: new process memory and a brand-new empty local folder."""
        self._n += 1
        ws = self.root / ("instance%d" % self._n)
        env = {"MAGETECH_WEB_PASSWORD": PASSWORD} if password else {}
        with mock.patch.dict(os.environ, env, clear=False):
            app = create_vercel_app(blob_module=self.blob, workspace=ws)
        return TestClient(app, base_url="https://magetech-schools.vercel.app")

    def login(self, client):
        r = client.post("/api/login", json={"password": PASSWORD})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("Secure", r.headers.get("set-cookie", ""))
        return cookie_of(r)


class VercelHosting(CloudBase):
    def test_password_and_files_survive_a_fresh_instance(self):
        c1 = self.new_instance()
        # the password came from MAGETECH_WEB_PASSWORD; first-run creation is not offered on the public domain
        status = c1.get("/api/auth/status").json()
        self.assertEqual((status["configured"], status["can_create"]), (True, False))
        self.assertEqual(c1.get("/api/state").status_code, 401)
        self.assertEqual(c1.post("/api/login", json={"password": "wrong-password"}).status_code, 401)
        cookie1 = self.login(c1)
        auth = self.blob.items.get("workspace/.web-auth.json")
        self.assertIsNotNone(auth, "the password file must be stored in the private blob store")
        self.assertNotIn(PASSWORD.encode(), auth)
        self.assertTrue(cookie1.startswith("magetech_session="))

        # upload a logo, save setup, create the files
        self.assertEqual(c1.post("/api/logo", files={"file": ("logo.jpg", LOGO.read_bytes())}, headers={"Cookie": cookie1}).status_code, 200)
        self.assertEqual(c1.post("/api/config", json=config_payload(), headers={"Cookie": cookie1}).status_code, 200)
        r = c1.post("/api/build", json={}, headers={"Cookie": cookie1})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(r.json()["created"]), 1)
        self.assertIn("workspace/school.config.json", self.blob.items)
        self.assertTrue(any(k.endswith(".xlsx") for k in self.blob.items))
        self.assertTrue(any(k.endswith(".docx") for k in self.blob.items))
        self.assertIn("workspace/assets/logo.png", self.blob.items)

        # a brand-new instance (cold start) with a new empty local folder sees everything
        c2 = self.new_instance()
        # the session cookie from the old instance still works (same secret, restored from Blob)
        st = c2.get("/api/state", headers={"Cookie": cookie1})
        self.assertEqual(st.status_code, 200, st.text)
        body = st.json()
        self.assertEqual(body["config"]["school"]["name"], "Cloud Test School")
        self.assertEqual(body["has_logo"], True)
        self.assertEqual([f["kind"] for f in body["files"] if f["kind"] == "workbook"], ["workbook"])
        # the logo and workbook download from the new instance
        self.assertEqual(c2.get("/api/logo", headers={"Cookie": cookie1}).status_code, 200)
        wb = next(f for f in body["files"] if f["kind"] == "workbook")
        dl = c2.get("/api/download", params={"path": wb["path"]}, headers={"Cookie": cookie1})
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl.content[:2], b"PK")
        # adding a pupil on the new instance shows up back on the first one
        add = c2.post("/api/pupils", json={"id": "C-1", "name": "Ada Obi", "cls": "Grade 1", "arm": "A"}, headers={"Cookie": cookie1})
        self.assertEqual(add.status_code, 200, add.text)
        self.assertEqual(c1.get("/api/state", headers={"Cookie": cookie1}).json()["pupils"], 1)

    def test_without_env_password_nobody_can_create_it_on_the_public_domain(self):
        c = self.new_instance(password=False)
        status = c.get("/api/auth/status").json()
        self.assertEqual((status["configured"], status["can_create"]), (False, False))
        r = c.post("/api/login", json={"password": PASSWORD, "confirm": PASSWORD})
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("workspace/.web-auth.json", self.blob.items)
        # even the first page redirects to the login screen; nothing is readable
        self.assertEqual(c.get("/").status_code, 307)
        self.assertEqual(c.get("/api/state").status_code, 401)

    def test_unchanged_requests_do_not_reupload_and_removals_sync(self):
        c = self.new_instance()
        cookie = self.login(c)
        self.assertEqual(c.post("/api/config", json=config_payload(), headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(c.post("/api/build", json={}, headers={"Cookie": cookie}).status_code, 200)
        before = self.blob.puts
        self.assertEqual(c.get("/api/state", headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(c.get("/api/state", headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(self.blob.puts, before, "reads must not re-upload unchanged files")
        # a file the app removes locally is removed from the blob store too:
        # an old-style logo.jpg is replaced by logo.png when a new logo is uploaded
        self.blob.items["workspace/assets/logo.jpg"] = b"old logo"
        r = c.post("/api/logo", files={"file": ("logo.jpg", LOGO.read_bytes())}, headers={"Cookie": cookie})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse("workspace/assets/logo.jpg" in self.blob.items)
        self.assertTrue("workspace/assets/logo.png" in self.blob.items)

    def test_cloud_storage_failure_gets_a_plain_message(self):
        c = self.new_instance()
        cookie = self.login(c)
        self.blob.fail_get = True
        r = c.get("/api/state", headers={"Cookie": cookie})
        self.assertEqual(r.status_code, 503)
        self.assertIn("cloud workspace could not be read", r.json()["detail"].lower())
        self.blob.fail_get = False
        self.blob.fail_put = True
        r = c.post("/api/config", json=config_payload(), headers={"Cookie": cookie})
        self.assertEqual(r.status_code, 500)
        self.assertIn("could not be saved to cloud storage", r.json()["detail"].lower())
        self.blob.fail_put = False
        # once storage is back, the app works again and the failed change was not half-saved
        self.assertEqual(c.post("/api/config", json=config_payload(), headers={"Cookie": cookie}).status_code, 200)

    def test_vercel_domain_is_allowed_and_other_hosts_are_refused(self):
        self.assertEqual(self.new_instance().get("/api/auth/status").status_code, 200)
        evil = TestClient(create_vercel_app(blob_module=self.blob, workspace=self.root / "evil"), base_url="http://evil.example")
        self.assertEqual(evil.get("/api/auth/status").status_code, 400)


if __name__ == "__main__":
    unittest.main()
