"""Shared access password for the local web app.

One password protects the whole workspace when the app is reached through a tunnel (for example
Cloudflare Tunnel). The password is stored only as a salted PBKDF2-HMAC-SHA256 hash in
``<workspace>/.web-auth.json``; sessions are signed, HTTP-only cookies (HMAC-SHA256).

Everything here is standard library only, like the rest of the project.
"""
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

COOKIE = "magetech_session"
SESSION_SECONDS = 7 * 24 * 3600
ITERATIONS = 200_000
MIN_LENGTH = 8
MAX_LENGTH = 200

__all__ = ["AuthStore", "COOKIE", "SESSION_SECONDS", "MIN_LENGTH", "MAX_LENGTH"]


class AuthStore:
    """Password hash + session secret for one workspace."""

    def __init__(self, path):
        self.path = Path(path)
        self._stamp = None
        self._data = self._read()

    def _file_stamp(self):
        try:
            stat = self.path.stat()
            return (stat.st_mtime_ns, stat.st_size)
        except OSError:
            return None

    def _read(self):
        try:
            self._stamp = self._file_stamp()
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("hash") and data.get("salt") and data.get("secret"):
                return data
        except Exception:
            pass
        return {}

    def _refresh(self):
        """Reload the file when another instance (or the cloud sync) replaced it."""
        present = self._file_stamp()
        if present is not None and present != self._stamp:
            self._data = self._read()

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(json.dumps(self._data), encoding="utf-8")
        os.replace(temporary, self.path)
        self._stamp = self._file_stamp()
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    @property
    def configured(self):
        self._refresh()
        return bool(self._data.get("hash") and self._data.get("salt") and self._data.get("secret"))

    @staticmethod
    def _hash(password, salt_hex, iterations):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                   bytes.fromhex(salt_hex), int(iterations)).hex()

    def set_password(self, password):
        """Set (or change) the password. Changing it signs every device out."""
        password = str(password or "")
        if len(password) < MIN_LENGTH:
            raise ValueError(f"Use at least {MIN_LENGTH} characters for the access password.")
        if len(password) > MAX_LENGTH:
            raise ValueError("That access password is too long.")
        salt = secrets.token_hex(16)
        self._data = {
            "hash": self._hash(password, salt, ITERATIONS),
            "salt": salt,
            "iterations": ITERATIONS,
            "secret": secrets.token_hex(32),
            "updated": int(time.time()),
        }
        self._write()

    def verify(self, password):
        self._refresh()
        if not self.configured:
            return False
        password = str(password or "")
        if not password or len(password) > MAX_LENGTH:
            return False
        try:
            expected = str(self._data["hash"])
            got = self._hash(password, self._data["salt"], self._data.get("iterations", ITERATIONS))
            return hmac.compare_digest(expected, got)
        except Exception:
            return False

    def ensure_password(self, password):
        """Used for MAGETECH_WEB_PASSWORD: set the password unless it already matches."""
        self._refresh()
        if not password or self.verify(password):
            return
        self.set_password(password)

    def _sign(self, value):
        key = bytes.fromhex(self._data["secret"])
        return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()

    def make_cookie(self, now=None):
        self._refresh()
        if not self.configured:
            return ""
        expires = int(now if now is not None else time.time()) + SESSION_SECONDS
        return f"{expires}.{self._sign(str(expires))}"

    def cookie_valid(self, token, now=None):
        self._refresh()
        if not token or not self.configured:
            return False
        try:
            expires_text, signature = str(token).split(".", 1)
            expires = int(expires_text)
        except (ValueError, AttributeError):
            return False
        if expires < int(now if now is not None else time.time()):
            return False
        try:
            return hmac.compare_digest(signature, self._sign(expires_text))
        except Exception:
            return False
