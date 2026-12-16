"""Multi-school portal tests (v2.0): self-signup, one private workspace per school, path links.

A fake in-memory Blob store stands in for Vercel Blob. Each portal instance gets a fresh local
temporary folder (like a new serverless instance), while the Blob store is shared.
"""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from httpx_free_client import TestClient
from magetech_report.web.auth import AuthStore
from magetech_report.web.cloud import delivery_store_id, fresh_get
from magetech_report.web.portal import create_portal_app

BASE = "https://magetech-schools.vercel.app"
LOGO = Path(__file__).resolve().parent.parent / "examples" / "assets" / "fmis_logo.jpg"


def config_payload(school="Cloud Test School"):
    return {
        "school": {"name": school, "motto": "Work", "address": "1 Road", "phones": ["0800"]},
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
    """The async subset of vercel.blob used by the portal and cloud.py."""

    def __init__(self):
        self.items = {}
        self.puts = 0

    async def query_blobs(self, prefix=None, **kw):
        for name in sorted(self.items):
            if prefix is None or name.startswith(prefix):
                yield SimpleNamespace(pathname=name, size=len(self.items[name]), etag="e", uploaded_at=None)

    async def get_blob(self, pathname, access=None, **kw):
        if pathname not in self.items:
            raise KeyError(pathname)
        return SimpleNamespace(body=self.items[pathname], metadata=SimpleNamespace(content_type="application/octet-stream"))

    async def put_blob(self, pathname, body, access=None, allow_overwrite=False, content_type=None, cache_control_max_age=None, **kw):
        if access != "private":
            raise AssertionError("school data must only be stored in the private blob store")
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


class PortalBase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.pop(k, None) for k in
                       ("MAGETECH_AUTH", "MAGETECH_WEB_PASSWORD", "MAGETECH_ALLOWED_HOSTS", "MAGETECH_MAX_SCHOOLS")}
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

    def new_portal(self, url=BASE):
        """A fresh serverless instance: new local temp folder, same private Blob store."""
        self._n += 1
        app = create_portal_app(blob_module=self.blob, root=self.root / ("portal%d" % self._n))
        return TestClient(app, base_url=url)

    def signup(self, client, name, code, email, password):
        r = client.post("/api/signup", json={"name": name, "code": code, "email": email,
                                             "password": password, "confirm": password})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["slug"], code)
        self.assertEqual(body["url"], "/s/%s/" % code)
        return cookie_of(r)

    def login(self, client, code, password):
        r = client.post("/s/%s/api/login" % code, json={"password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return cookie_of(r)


class SignupAndWorkspace(PortalBase):
    def test_landing_signup_gives_a_blank_private_school_workspace(self):
        c = self.new_portal()
        page = c.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Set up your school", page.text)
        self.assertIn("Open my school", page.text)
        self.assertNotIn("http://", page.text)
        self.assertEqual(c.get("/api/schools/no-such-school").status_code, 404)
        self.assertEqual(c.get("/s/unknown-school/").status_code, 404)
        self.assertEqual(c.get("/s/unknown-school/api/state").status_code, 404)

        r = c.post("/api/signup", json={"name": "Green Valley Academy", "code": "green-valley",
                                        "email": "head@greenvalley.example", "password": "green-valley-1",
                                        "confirm": "green-valley-1"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["slug"], "green-valley")
        self.assertEqual(r.json()["url"], "/s/green-valley/")
        cookie = cookie_of(r)
        self.assertIn("Path=/s/green-valley", r.headers.get("set-cookie", ""))
        self.assertIn("Secure", r.headers.get("set-cookie", ""))
        # stored in the private store, password never in clear text
        self.assertIn("schools/green-valley/.web-auth.json", self.blob.items)
        self.assertNotIn(b"green-valley-1", self.blob.items["schools/green-valley/.web-auth.json"])
        registry = json.loads(self.blob.items["registry.json"])
        self.assertEqual(registry["schools"]["green-valley"]["name"], "Green Valley Academy")
        self.assertIn("green-valley", self.blob.items and registry["schools"])

        # the school app lives at /s/<code>/, protected by its own password
        self.assertEqual(c.get("/s/green-valley/").status_code, 307)
        self.assertEqual(c.get("/s/green-valley/").headers.get("location"), "/s/green-valley/login")
        self.assertEqual(c.get("/s/green-valley/api/state").status_code, 401)
        login_page = c.get("/s/green-valley/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn("Magetech", login_page.text)
        state = c.get("/s/green-valley/api/state", headers={"Cookie": cookie})
        self.assertEqual(state.status_code, 200, state.text)
        self.assertFalse(state.json()["configured"])  # blank: the setup wizard opens
        self.assertEqual(state.json()["pupils"], 0)
        app_page = c.get("/s/green-valley/", headers={"Cookie": cookie})
        self.assertEqual(app_page.status_code, 200)
        self.assertIn("Magetech", app_page.text)
        # no trailing slash -> canonical path
        bare = c.get("/s/green-valley", headers={"Cookie": cookie})
        self.assertEqual(bare.status_code, 308)
        self.assertEqual(bare.headers.get("location"), "/s/green-valley/")
        # public lookup returns only the code and name
        info = c.get("/api/schools/green-valley")
        self.assertEqual(info.status_code, 200)
        self.assertEqual(info.json(), {"slug": "green-valley", "name": "Green Valley Academy"})

        # set up the school and build its files under its own prefix
        self.assertEqual(c.post("/s/green-valley/api/config", json=config_payload(), headers={"Cookie": cookie}).status_code, 200)
        build = c.post("/s/green-valley/api/build", json={}, headers={"Cookie": cookie})
        self.assertEqual(build.status_code, 200, build.text)
        self.assertEqual(len(build.json()["created"]), 1)
        state = c.get("/s/green-valley/api/state", headers={"Cookie": cookie}).json()
        self.assertTrue(state["configured"])
        self.assertTrue(any(f["kind"] == "workbook" for f in state["files"]))
        self.assertTrue(all(k.startswith("schools/green-valley/") for k in self.blob.items if k != "registry.json"))
        # a fresh login on the school path works; wrong password is refused
        self.assertEqual(c.post("/s/green-valley/api/login", json={"password": "wrong-password"}).status_code, 401)
        again = self.login(c, "green-valley", "green-valley-1")
        self.assertEqual(c.get("/s/green-valley/api/state", headers={"Cookie": again}).status_code, 200)

    def test_two_schools_are_isolated_and_passwords_do_not_cross(self):
        c = self.new_portal()
        a = self.signup(c, "Alpha Academy", "alpha-academy", "a@alpha.example", "alpha-pass-1")
        b = self.signup(c, "Beta College", "beta-college", "b@beta.example", "beta-pass-2")
        # both start blank
        self.assertFalse(c.get("/s/alpha-academy/api/state", headers={"Cookie": a}).json()["configured"])
        self.assertFalse(c.get("/s/beta-college/api/state", headers={"Cookie": b}).json()["configured"])
        # configure Alpha only
        self.assertEqual(c.post("/s/alpha-academy/api/config", json=config_payload("Alpha Academy"), headers={"Cookie": a}).status_code, 200)
        self.assertEqual(c.post("/s/alpha-academy/api/build", json={}, headers={"Cookie": a}).status_code, 200)
        # Beta sees nothing of Alpha
        beta = c.get("/s/beta-college/api/state", headers={"Cookie": b}).json()
        self.assertFalse(beta["configured"])
        self.assertEqual(beta["files"], [])
        # Alpha's cookie and password do not open Beta, and vice versa
        self.assertEqual(c.get("/s/beta-college/api/state", headers={"Cookie": a}).status_code, 401)
        self.assertEqual(c.get("/s/alpha-academy/api/state", headers={"Cookie": b}).status_code, 401)
        self.assertEqual(c.post("/s/beta-college/api/login", json={"password": "alpha-pass-1"}).status_code, 401)
        self.assertEqual(c.post("/s/alpha-academy/api/login", json={"password": "beta-pass-2"}).status_code, 401)
        self.assertEqual(c.post("/s/beta-college/api/login", json={"password": "beta-pass-2"}).status_code, 200)
        # storage is separated by prefix
        alpha_keys = [k for k in self.blob.items if k.startswith("schools/alpha-academy/")]
        beta_keys = [k for k in self.blob.items if k.startswith("schools/beta-college/")]
        self.assertTrue(alpha_keys and beta_keys)
        self.assertFalse(any("Beta" in str(self.blob.items[k]) for k in alpha_keys))
        registry = json.loads(self.blob.items["registry.json"])
        self.assertEqual(sorted(registry["schools"]), ["alpha-academy", "beta-college"])

    def test_a_fresh_instance_keeps_the_school_password_and_files(self):
        p1 = self.new_portal()
        cookie = self.signup(p1, "Fresh Start School", "fresh-start", "x@fresh.example", "fresh-pass-9")
        self.assertEqual(p1.post("/s/fresh-start/api/config", json=config_payload("Fresh Start School"), headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(p1.post("/s/fresh-start/api/logo", files={"file": ("logo.jpg", LOGO.read_bytes())}, headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(p1.post("/s/fresh-start/api/build", json={}, headers={"Cookie": cookie}).status_code, 200)

        p2 = self.new_portal()  # cold start: new empty local folder, same private Blob store
        self.assertEqual(p2.get("/s/fresh-start/api/state", headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(p2.get("/s/fresh-start/").status_code, 307)
        self.assertEqual(cookie[:1], "m")  # a real cookie header was captured
        self.assertEqual(p2.post("/s/fresh-start/api/login", json={"password": "wrong-password"}).status_code, 401)
        login_cookie = self.login(p2, "fresh-start", "fresh-pass-9")
        st = p2.get("/s/fresh-start/api/state", headers={"Cookie": login_cookie}).json()
        self.assertTrue(st["configured"])
        self.assertTrue(st["has_logo"])
        self.assertTrue(any(f["kind"] == "workbook" for f in st["files"]))
        wb = next(f for f in st["files"] if f["kind"] == "workbook")
        dl = p2.get("/s/fresh-start/api/download", params={"path": wb["path"]}, headers={"Cookie": login_cookie})
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl.content[:2], b"PK")


class LegacyMigration(PortalBase):
    def test_old_single_school_workspace_becomes_a_school_at_its_own_path(self):
        # emulate the previous single-school deployment: everything under workspace/
        auth_dir = self.root / "seed"
        auth_dir.mkdir(parents=True, exist_ok=True)
        store = AuthStore(auth_dir / ".web-auth.json")
        store.set_password("legacy-pass-9")
        self.blob.items["workspace/school.config.json"] = json.dumps(config_payload("Fahad Memorial International School, Bachirawa Kano")).encode("utf-8")
        self.blob.items["workspace/.web-auth.json"] = (auth_dir / ".web-auth.json").read_bytes()
        self.blob.items["workspace/output/old.txt"] = b"old"

        c = self.new_portal()
        # first visit to the school path moves the old folder and registers "fahad-memorial"
        r = c.get("/s/fahad-memorial/")
        self.assertEqual(r.status_code, 307)
        self.assertEqual(r.headers.get("location"), "/s/fahad-memorial/login")
        registry = json.loads(self.blob.items["registry.json"])
        self.assertEqual(registry["schools"]["fahad-memorial"]["name"], "Fahad Memorial International School, Bachirawa Kano")
        self.assertNotIn("workspace/school.config.json", self.blob.items)
        self.assertIn("schools/fahad-memorial/output/old.txt", self.blob.items)
        self.assertEqual(self.blob.items["schools/fahad-memorial/output/old.txt"], b"old")
        # the old password still opens the school
        self.assertEqual(c.post("/s/fahad-memorial/api/login", json={"password": "wrong-password"}).status_code, 401)
        cookie = self.login(c, "fahad-memorial", "legacy-pass-9")
        st = c.get("/s/fahad-memorial/api/state", headers={"Cookie": cookie}).json()
        self.assertTrue(st["configured"])
        self.assertEqual(st["config"]["school"]["name"], "Fahad Memorial International School, Bachirawa Kano")
        # the landing page plus "Open my school" lookup finds it
        self.assertEqual(c.get("/api/schools/fahad-memorial").json()["name"], "Fahad Memorial International School, Bachirawa Kano")


class SignupRules(PortalBase):
    def test_signup_validation_and_duplicate_code(self):
        c = self.new_portal()
        cases = [
            ({"name": "", "code": "abc", "email": "a@b.example", "password": "good-password"}, 400),
            ({"name": "Good School", "code": "good-school", "email": "not-an-email", "password": "good-password"}, 400),
            ({"name": "Good School", "code": "good-school", "email": "a@b.example", "password": "short"}, 400),
            ({"name": "Good School", "code": "good-school", "email": "a@b.example", "password": "good-password", "confirm": "different-pass"}, 400),
            ({"name": "Good School", "code": "api", "email": "a@b.example", "password": "good-password"}, 400),
            ({"name": "Good School", "code": "ab", "email": "a@b.example", "password": "good-password"}, 400),
        ]
        for payload, expected in cases:
            r = c.post("/api/signup", json=payload)
            self.assertEqual(r.status_code, expected, payload)
        self.signup(c, "Good School", "good-school", "a@b.example", "good-password")
        dup = c.post("/api/signup", json={"name": "Another School", "code": "good-school", "email": "c@d.example",
                                          "password": "good-password", "confirm": "good-password"})
        self.assertEqual(dup.status_code, 409)
        self.assertIn("already taken", dup.json()["detail"].lower())
        # no auto code when omitted: made from the first words of the name
        r = c.post("/api/signup", json={"name": "Wisdom Bright Academy", "email": "w@d.example", "password": "good-password"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["slug"], "wisdom-bright")
        r = c.post("/api/signup", json={"name": "Wisdom Bright College", "email": "w2@d.example", "password": "good-password"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["slug"], "wisdom-bright-2")

    def test_ui_pages_use_relative_api_paths_and_the_landing_page_is_self_contained(self):
        static = Path(__file__).resolve().parent.parent / "src" / "magetech_report" / "web" / "static"
        for name in ("index.html", "login.html"):
            html = (static / name).read_text(encoding="utf-8")
            self.assertNotIn('"/api/', html, name + " must call the API relative to the school path")
        landing = (static / "landing.html").read_text(encoding="utf-8")
        self.assertIn("Set up your school", landing)
        self.assertIn("Open my school", landing)
        self.assertNotIn("http://", landing)
        self.assertNotIn("https://", landing)
        self.assertNotIn("<script src", landing)

    def test_host_filter_and_unknown_school_api(self):
        c = self.new_portal()
        self.assertEqual(c.get("/login").status_code, 307)
        self.assertEqual(c.get("/login").headers.get("location"), "/")
        evil = TestClient(create_portal_app(blob_module=self.blob, root=self.root / "evil"), base_url="http://evil.example")
        self.assertEqual(evil.get("/").status_code, 400)
        self.assertEqual(c.get("/s/no-such-school/api/state").status_code, 404)
        self.assertEqual(c.get("/s/no-such-school/").status_code, 404)


class FreshReads(unittest.TestCase):
    """Vercel Blob caches reads for up to 60 s after an overwrite; the sync must bypass it."""

    def test_reads_use_the_cache_zero_delivery_url(self):
        import asyncio
        calls = []

        class RecordingBlob:
            async def get_blob(self, url_or_pathname, access=None, **kw):
                calls.append((url_or_pathname, access))
                return SimpleNamespace(body=b"fresh")

        with mock.patch.dict(os.environ, {"BLOB_STORE_ID": "store_ABC123", "BLOB_READ_WRITE_TOKEN": ""}, clear=False):
            self.assertEqual(delivery_store_id(), "ABC123")
            result = asyncio.run(fresh_get(RecordingBlob(), "schools/my school/output/a b.xlsx", "private"))
            self.assertEqual(result.body, b"fresh")
        self.assertEqual(calls[-1][0], "https://abc123.private.blob.vercel-storage.com/schools/my%20school/output/a%20b.xlsx?cache=0")
        self.assertEqual(calls[-1][1], "private")

    def test_store_id_can_come_from_the_read_write_token(self):
        with mock.patch.dict(os.environ, {"BLOB_STORE_ID": "", "BLOB_READ_WRITE_TOKEN": "vercel_blob_rw_Store9_abc_secret"}, clear=False):
            self.assertEqual(delivery_store_id(), "Store9")

    def test_missing_blob_in_a_fresh_read_is_treated_as_absent(self):
        class MissingBlob:
            async def get_blob(self, url_or_pathname, access=None, **kw):
                err = FileNotFoundError("The requested blob does not exist")
                err.status_code = 404
                raise err

        from magetech_report.web.portal import _read_optional
        with mock.patch.dict(os.environ, {"BLOB_STORE_ID": "store_ABC123"}, clear=False):
            self.assertIsNone(asyncio.run(_read_optional(MissingBlob(), "registry.json", "private")))


if __name__ == "__main__":
    unittest.main()
