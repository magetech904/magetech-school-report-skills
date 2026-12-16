"""Access password + Cloudflare Tunnel hosting tests (v1.3)."""
import os
import tempfile
import unittest
from pathlib import Path

from httpx_free_client import TestClient
from magetech_report.web import auth as auth_mod
from magetech_report.web.app import create_app

PASSWORD = "school-pass-123"


def cookie_of(response):
    raw = response.headers.get("set-cookie", "")
    return raw.split(";")[0] if raw else ""


class AuthBase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.pop(k, None) for k in ("MAGETECH_AUTH", "MAGETECH_WEB_PASSWORD")}
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        self.c = TestClient(create_app(self.ws), base_url="http://127.0.0.1")

    def tearDown(self):
        self._tmp.cleanup()
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def create_password(self, password=PASSWORD):
        r = self.c.post("/api/login", json={"password": password, "confirm": password})
        self.assertEqual(r.status_code, 200, r.text)
        return cookie_of(r)


class Gate(AuthBase):
    def test_unauthenticated_requests_are_blocked(self):
        page = self.c.get("/")
        self.assertEqual(page.status_code, 307)
        self.assertEqual(page.headers.get("location"), "/login")
        state = self.c.get("/api/state")
        self.assertEqual(state.status_code, 401)
        self.assertIn("password", state.json()["detail"].lower())
        login = self.c.get("/login")
        self.assertEqual(login.status_code, 200)
        self.assertIn("Magetech", login.text)
        status = self.c.get("/api/auth/status").json()
        self.assertEqual((status["configured"], status["authenticated"], status["can_create"]), (False, False, True))
        # downloads also need the password
        self.assertEqual(self.c.get("/api/download/all").status_code, 401)

    def test_first_run_create_login_and_logout(self):
        short = self.c.post("/api/login", json={"password": "short", "confirm": "short"})
        self.assertEqual(short.status_code, 400)
        self.assertIn("at least 8", short.json()["detail"])
        mismatch = self.c.post("/api/login", json={"password": PASSWORD, "confirm": PASSWORD + "x"})
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("do not match", mismatch.json()["detail"])
        cookie = self.create_password()
        self.assertTrue(cookie.startswith(auth_mod.COOKIE + "="))
        auth_file = self.ws / ".web-auth.json"
        self.assertTrue(auth_file.exists())
        self.assertNotIn(PASSWORD, auth_file.read_text(encoding="utf-8"))  # never stored in plain text
        status = self.c.get("/api/auth/status", headers={"Cookie": cookie}).json()
        self.assertEqual((status["configured"], status["authenticated"]), (True, True))
        self.assertEqual(self.c.get("/api/state", headers={"Cookie": cookie}).status_code, 200)
        self.assertEqual(self.c.get("/api/state").status_code, 401)
        # wrong password
        wrong = self.c.post("/api/login", json={"password": "not-the-password"})
        self.assertEqual(wrong.status_code, 401)
        self.assertIn("not correct", wrong.json()["detail"])
        # logout clears the cookie (client drops it)
        out = self.c.post("/api/logout", headers={"Cookie": cookie})
        self.assertEqual(out.status_code, 200)
        self.assertIn("magetech_session=", out.headers.get("set-cookie", ""))
        # a fresh login works
        again = self.c.post("/api/login", json={"password": PASSWORD})
        self.assertEqual(again.status_code, 200)
        self.assertEqual(self.c.get("/api/state", headers={"Cookie": cookie_of(again)}).status_code, 200)

    def test_remote_visitor_cannot_create_the_first_password(self):
        remote = TestClient(create_app(self.ws), base_url="https://quiet-river-123.trycloudflare.com")
        status = remote.get("/api/auth/status").json()
        self.assertEqual(status["can_create"], False)
        r = remote.post("/api/login", json={"password": "attacker-password", "confirm": "attacker-password"})
        self.assertEqual(r.status_code, 403)
        self.assertIn("owner", r.json()["detail"].lower())
        self.assertFalse((self.ws / ".web-auth.json").exists())
        # the owner sets it locally; then the remote visitor can log in
        self.create_password()
        remote = TestClient(create_app(self.ws), base_url="https://quiet-river-123.trycloudflare.com")
        r = remote.post("/api/login", json={"password": PASSWORD})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(remote.get("/api/state", headers={"Cookie": cookie_of(r)}).status_code, 200)

    def test_cookie_is_secure_behind_https_tunnel(self):
        self.create_password()
        local = self.c.post("/api/login", json={"password": PASSWORD})
        local_cookie = local.headers.get("set-cookie", "").lower()
        self.assertIn("httponly", local_cookie)
        self.assertIn("samesite=lax", local_cookie)
        self.assertNotIn("secure", local_cookie)
        remote = TestClient(create_app(self.ws), base_url="https://quiet-river-123.trycloudflare.com")
        r = remote.post("/api/login", json={"password": PASSWORD}, headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("secure", r.headers.get("set-cookie", "").lower())

    def test_tunnel_hosts_allowed_and_other_hosts_refused(self):
        remote = TestClient(create_app(self.ws), base_url="https://quiet-river-123.trycloudflare.com")
        self.assertEqual(remote.get("/api/auth/status").status_code, 200)
        evil = TestClient(create_app(self.ws), base_url="http://evil.example")
        self.assertEqual(evil.get("/api/auth/status").status_code, 400)

    def test_login_is_rate_limited(self):
        self.create_password()
        for _ in range(4):
            self.assertEqual(self.c.post("/api/login", json={"password": "wrong-password"}).status_code, 401)
        fifth = self.c.post("/api/login", json={"password": "wrong-password"})
        self.assertEqual(fifth.status_code, 429)
        blocked = self.c.post("/api/login", json={"password": PASSWORD})
        self.assertEqual(blocked.status_code, 429)


class PasswordManagement(AuthBase):
    def test_changing_password_signs_old_sessions_out(self):
        cookie = self.create_password()
        store = auth_mod.AuthStore(self.ws / ".web-auth.json")
        store.set_password("another-good-password")
        app = create_app(self.ws)
        client = TestClient(app, base_url="http://127.0.0.1")
        self.assertEqual(client.get("/api/state", headers={"Cookie": cookie}).status_code, 401)
        r = client.post("/api/login", json={"password": "another-good-password"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(client.get("/api/state", headers={"Cookie": cookie_of(r)}).status_code, 200)

    def test_env_password_sets_up_the_workspace(self):
        os.environ["MAGETECH_WEB_PASSWORD"] = "env-password-9"
        try:
            client = TestClient(create_app(self.ws), base_url="http://127.0.0.1")
        finally:
            os.environ.pop("MAGETECH_WEB_PASSWORD", None)
        status = client.get("/api/auth/status").json()
        self.assertEqual((status["configured"], status["can_create"]), (True, False))
        self.assertEqual(client.post("/api/login", json={"password": "env-password-9"}).status_code, 200)
        self.assertEqual(client.post("/api/login", json={"password": "wrong-password"}).status_code, 401)

    def test_cli_sets_the_password(self):
        from magetech_report import cli

        workspace = self.ws / "ws-cli"
        workspace.mkdir()
        rc = cli.main(["password", "--workspace", str(workspace), "--password", "cli-password-1"])
        self.assertEqual(rc, 0)
        self.assertTrue((workspace / ".web-auth.json").exists())
        client = TestClient(create_app(workspace), base_url="http://127.0.0.1")
        self.assertEqual(client.post("/api/login", json={"password": "cli-password-1"}).status_code, 200)

    def test_ui_has_sign_out_and_login_page_is_offline_ready(self):
        static = Path(__file__).resolve().parent.parent / "src" / "magetech_report" / "web" / "static"
        index = (static / "index.html").read_text(encoding="utf-8")
        self.assertIn("api/logout", index)
        self.assertNotIn('"/api/', index)  # API calls are relative, so the page works under /s/<school>/
        login = (static / "login.html").read_text(encoding="utf-8")
        self.assertIn("Magetech", login)
        self.assertIn("api/auth/status", login)
        self.assertNotIn('"/api/', login)
        self.assertNotIn("http://", login)
        self.assertNotIn("<script src", login)
        self.assertNotIn("<link rel=\"stylesheet\"", login)


if __name__ == "__main__":
    unittest.main()
