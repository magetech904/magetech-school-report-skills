"""Multi-school portal for the hosted app: self-signup, one private workspace per school.

URLs
  /                          landing page: "Set up your school" and "Open your school"
  POST /api/signup           create a school workspace (self-service, own password)
  GET  /api/schools/<code>   public lookup of a school name by its code
  /s/<code>/...              that school's report workspace (own password, own data)

Storage (private Vercel Blob store)
  registry.json              {"schools": {<code>: {name, email, created_at, ...}}}
  schools/<code>/...         that school's workspace files (config, logo, output, pdf, .web-auth.json)

Older single-school deployments kept everything under workspace/. On first use that folder is moved
to schools/<code>/ (code made from the first words of the school name) and registered, so the
existing school keeps its files and its password.

Each school's app is the normal create_app(...) mounted under /s/<code>, with a cookie scoped to
that path; BlobWorkspaceMiddleware mirrors the school's folder to/from its own Blob prefix on every
request. Schools cannot read or change each other's data: different Blob prefix, different password
hash and different session secret.
"""
import asyncio
import json
import logging
import os
import re
import tempfile
import time
import weakref
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .. import __version__
from . import auth as auth_mod
from .app import create_app
from .cloud import BlobWorkspaceMiddleware, fresh_get

log = logging.getLogger("magetech_report.portal")

STATIC = Path(__file__).parent / "static"

CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RESERVED = {"api", "s", "login", "logout", "signup", "schools", "static", "assets", "admin", "www", "favicon"}
LEGACY_PREFIX = "workspace/"
SCHOOLS_PREFIX = "schools/"
REGISTRY = "registry.json"
AUTH_FILE = ".web-auth.json"
SIGNUP_WINDOW = 600          # seconds
SIGNUP_LIMIT = 10            # new schools per IP per window (per warm instance)
MAX_SCHOOLS = int(os.environ.get("MAGETECH_MAX_SCHOOLS", "500"))

_EXT_TYPES = {
    ".json": "application/json",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

_locks = weakref.WeakKeyDictionary()


def _loop_lock():
    loop = asyncio.get_running_loop()
    lock = _locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _locks[loop] = lock
    return lock


def _content_type(rel):
    return _EXT_TYPES.get(Path(rel).suffix.lower(), "application/octet-stream")


def slugify_school(name):
    """A short, readable school code: the first two words of the name (``Fahad Memorial...`` -> ``fahad-memorial``)."""
    head = str(name or "").split(",")[0]
    words = re.findall(r"[a-z0-9]+", head.lower())
    base = "-".join(words[:2]) or "school"
    return base[:40].strip("-")


def unique_slug(base, taken):
    base = (base or "school")[:40].strip("-") or "school"
    slug, n = base, 2
    while slug in taken:
        suffix = f"-{n}"
        slug = base[: 40 - len(suffix)].rstrip("-") + suffix
        n += 1
    return slug


def _is_missing(exc):
    if isinstance(exc, KeyError) or getattr(exc, "status_code", None) == 404:
        return True
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    return "notfound" in name or "not found" in text or "404" in text


async def _read_optional(blob, pathname, access):
    try:
        # fresh_get reads from origin (cache bypass), so a just-written registry or password
        # file is visible immediately on every instance.
        result = await fresh_get(blob, pathname, access)
    except Exception as exc:  # noqa: BLE001 - the SDK has its own not-found error type
        if _is_missing(exc):
            return None
        raise
    if result is None:
        return None
    body = getattr(result, "body", None)
    return bytes(body) if body is not None else None


async def _list_blobs(blob, prefix):
    names = []
    async for item in blob.query_blobs(prefix=prefix):
        name = getattr(item, "pathname", "") or ""
        if name.startswith(prefix) and not name.endswith("/"):
            names.append(name)
    return names


class Registry:
    """The list of schools, stored as one private JSON blob. Handles the one-time move of an old
    single-school ``workspace/`` folder into a registered school."""

    def __init__(self, blob, access="private"):
        self.blob = blob
        self.access = access

    async def _read(self):
        raw = await _read_optional(self.blob, REGISTRY, self.access)
        if raw is None:
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            log.exception("registry.json is not valid JSON; starting from the legacy folder if present")
            return None
        if not isinstance(data, dict) or not isinstance(data.get("schools"), dict):
            return None
        return data

    async def _write(self, data):
        data = dict(data)
        data["updated"] = int(time.time())
        await self.blob.put_blob(
            REGISTRY, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"),
            access=self.access, allow_overwrite=True, content_type="application/json",
            cache_control_max_age=0,
        )

    async def _load_locked(self):
        data = await self._read()
        if data is not None:
            return data
        data = await self._migrate_legacy()
        return data

    async def load(self):
        async with _loop_lock():
            return await self._load_locked()

    async def _migrate_legacy(self):
        names = await _list_blobs(self.blob, LEGACY_PREFIX)
        data = {"schools": {}, "updated": int(time.time())}
        if names:
            school_name = "Our School"
            if (LEGACY_PREFIX + "school.config.json") in names:
                raw = await _read_optional(self.blob, LEGACY_PREFIX + "school.config.json", self.access)
                try:
                    cfg = json.loads(raw.decode("utf-8")) if raw else {}
                    school_name = str((cfg.get("school") or {}).get("name") or school_name).strip() or school_name
                except Exception:
                    pass
            slug = unique_slug(slugify_school(school_name), set())
            for name in names:
                rel = name[len(LEGACY_PREFIX):]
                body = await _read_optional(self.blob, name, self.access)
                if body is None:
                    continue
                await self.blob.put_blob(
                    SCHOOLS_PREFIX + slug + "/" + rel, body, access=self.access,
                    allow_overwrite=True, content_type=_content_type(rel), cache_control_max_age=0,
                )
            await self.blob.delete_blob(names)
            data["schools"][slug] = {"name": school_name, "email": "", "created_at": int(time.time()), "migrated": True}
            log.info("Moved the old single-school workspace into school %s", slug)
        await self._write(data)
        return data

    async def get(self, slug):
        data = await self.load()
        return data["schools"].get(slug)

    async def add(self, slug, entry):
        async with _loop_lock():
            data = await self._load_locked()
            if slug in data["schools"]:
                raise HTTPException(409, "That school code is already taken. Please choose another one.")
            if len(data["schools"]) >= MAX_SCHOOLS:
                raise HTTPException(503, "This server has reached its school limit. Please contact the owner.")
            data["schools"][slug] = entry
            await self._write(data)
            return data


class SchoolDispatcher:
    """ASGI app mounted at /s: sends /s/<code>/... to that school's own workspace app."""

    def __init__(self, blob, registry, root, access="private"):
        self.blob = blob
        self.registry = registry
        self.root = Path(root)
        self.access = access
        self._apps = {}
        self._build_lock = None

    async def _app_for(self, slug):
        if self._build_lock is None:
            self._build_lock = asyncio.Lock()
        async with self._build_lock:
            existing = self._apps.get(slug)
            if existing is not None:
                return existing
            ws = self.root / slug
            base = "/s/" + slug
            inner = create_app(ws, auth=True, base_path=base, env_password=False)
            wrapped = BlobWorkspaceMiddleware(
                inner, workspace=str(ws), blob_module=self.blob, access=self.access,
                prefix=SCHOOLS_PREFIX + slug + "/",
            )
            self._apps[slug] = wrapped
            return wrapped

    @staticmethod
    async def _send_json(send, status, payload):
        body = json.dumps(payload).encode("utf-8")
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    @staticmethod
    async def _send_html(send, status, html):
        body = html.encode("utf-8")
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"text/html; charset=utf-8"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return
        raw = scope.get("path", "") or "/"
        if raw.startswith("/s/"):
            raw = raw[2:]  # tolerate the un-stripped prefix too
        parts = raw.split("/", 2)  # ['', '<slug>', '<rest>']
        no_slash = (len(parts) == 2)  # "/<slug>" only; sub-paths never redirect
        slug = parts[1].strip().lower() if len(parts) > 1 else ""
        remainder = "/" + (parts[2] if len(parts) > 2 else "")
        api_call = remainder.startswith("/api/")

        if not slug or not CODE_RE.match(slug):
            if api_call:
                await self._send_json(send, 404, {"detail": "School not found."})
            else:
                await self._send_html(send, 404, "<!doctype html><meta charset=utf-8><title>School not found</title><p>School not found. <a href='/'>Go to the home page</a>.</p>")
            return
        try:
            entry = await self.registry.get(slug)
        except Exception:
            log.exception("Could not read the school list")
            if api_call:
                await self._send_json(send, 503, {"detail": "The school list could not be read. Please try again."})
            else:
                await self._send_html(send, 503, "<!doctype html><meta charset=utf-8><title>Please try again</title><p>The app could not be reached. <a href='/'>Try again</a>.</p>")
            return
        if entry is None:
            if api_call:
                await self._send_json(send, 404, {"detail": "School not found."})
            else:
                await self._send_html(send, 404, "<!doctype html><meta charset=utf-8><title>School not found</title><p>No school with this code was found. <a href='/'>Set up your school or open another one</a>.</p>")
            return
        if no_slash:
            await send({"type": "http.response.start", "status": 308, "headers": [(b"location", ("/s/" + slug + "/").encode())]})
            await send({"type": "http.response.body", "body": b""})
            return
        try:
            app = await self._app_for(slug)
        except Exception:
            log.exception("Could not open the school workspace")
            if api_call:
                await self._send_json(send, 503, {"detail": "The school workspace could not be opened. Please try again."})
            else:
                await self._send_html(send, 503, "<!doctype html><meta charset=utf-8><title>Please try again</title><p>The school workspace could not be opened. <a href='/s/" + slug + "/'>Try again</a>.</p>")
            return
        child = dict(scope)
        child["path"] = remainder
        child["raw_path"] = remainder.encode("utf-8")
        root_path = scope.get("root_path", "") or ""
        child["root_path"] = root_path.rstrip("/") + "/s/" + slug
        await app(child, receive, send)


class PortalHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return response


def _allowed_hosts():
    hosts = ["127.0.0.1", "localhost", "testserver", "*.trycloudflare.com", "*.vercel.app"]
    for extra in re.split(r"[,\s]+", os.environ.get("MAGETECH_ALLOWED_HOSTS", "")):
        if extra and extra not in hosts:
            hosts.append(extra)
    return hosts


def create_portal_app(blob_module=None, root=None, access="private"):
    """Build the hosted multi-school portal (landing + self-signup + /s/<code>/ workspaces)."""
    if blob_module is None:
        from vercel import blob as blob_module
    root = Path(root) if root else Path(os.environ.get("MAGETECH_CLOUD_WORKSPACE") or (Path(tempfile.gettempdir()) / "magetech_schools"))
    root.mkdir(parents=True, exist_ok=True)
    registry = Registry(blob_module, access=access)
    dispatcher = SchoolDispatcher(blob_module, registry, root, access=access)
    signup_hits = {}

    app = FastAPI(title="Magetech School Reports", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(PortalHeaders)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts())

    @app.get("/")
    def landing():
        return FileResponse(STATIC / "landing.html", headers={"Cache-Control": "no-store"})

    @app.get("/login")
    def old_login():
        return RedirectResponse("/", status_code=307)

    @app.get("/api/schools/{slug}")
    async def school_info(slug: str):
        code = slug.strip().lower()
        if not CODE_RE.match(code):
            raise HTTPException(404, "No school found with that code.")
        entry = await registry.get(code)
        if entry is None:
            raise HTTPException(404, "No school found with that code.")
        return {"slug": code, "name": entry.get("name", "")}

    @app.post("/api/signup")
    async def signup(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        name = str(body.get("name") or "").strip()
        email = str(body.get("email") or "").strip()
        password = str(body.get("password") or "")
        confirm = body.get("confirm")
        code = str(body.get("code") or "").strip().lower()

        if not (2 <= len(name) <= 120):
            raise HTTPException(400, "Please enter your school's name (at least 2 characters).")
        if len(email) > 160 or not EMAIL_RE.match(email):
            raise HTTPException(400, "Please enter a valid email address.")
        if len(password) < auth_mod.MIN_LENGTH:
            raise HTTPException(400, f"Use at least {auth_mod.MIN_LENGTH} characters for the password.")
        if len(password) > auth_mod.MAX_LENGTH:
            raise HTTPException(400, "That password is too long.")
        if confirm is not None and password != str(confirm):
            raise HTTPException(400, "The two passwords do not match.")

        client = (request.headers.get("cf-connecting-ip")
                  or (request.client.host if request.client else "") or "?").strip()
        now = time.time()
        hits = [t for t in signup_hits.get(client, []) if now - t < SIGNUP_WINDOW]
        if len(hits) >= SIGNUP_LIMIT:
            raise HTTPException(429, "Too many new schools from this connection. Please wait a few minutes and try again.")
        signup_hits[client] = hits + [now]

        data = await registry.load()
        taken = set(data["schools"])
        if not code:
            code = unique_slug(slugify_school(name), taken)
        elif not CODE_RE.match(code) or code in RESERVED:
            raise HTTPException(400, "The school code should be 3–40 lower-case letters, numbers or dashes, start and end with a letter or number, and not be a reserved word.")
        elif code in taken:
            raise HTTPException(409, "That school code is already taken. Please choose another one.")

        ws = root / code
        try:
            ws.mkdir(parents=True, exist_ok=True)
            (ws / "assets").mkdir(exist_ok=True)
            (ws / "output").mkdir(exist_ok=True)
            (ws / "pdf").mkdir(exist_ok=True)
            store = auth_mod.AuthStore(ws / AUTH_FILE)
            try:
                store.set_password(password)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
            auth_bytes = (ws / AUTH_FILE).read_bytes()
            await blob_module.put_blob(
                SCHOOLS_PREFIX + code + "/" + AUTH_FILE, auth_bytes, access=access,
                allow_overwrite=True, content_type="application/json", cache_control_max_age=0,
            )
            try:
                await registry.add(code, {"name": name, "email": email, "created_at": int(now)})
            except Exception:
                try:
                    await blob_module.delete_blob([SCHOOLS_PREFIX + code + "/" + AUTH_FILE])
                except Exception:
                    pass
                raise
        except HTTPException:
            raise
        except Exception:
            log.exception("Could not create the school workspace")
            raise HTTPException(500, "Could not create the school workspace. Please try again.")

        response = JSONResponse({"ok": True, "slug": code, "url": f"/s/{code}/", "name": name})
        secure = (request.url.scheme == "https"
                  or (request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https"))
        response.set_cookie(auth_mod.COOKIE, store.make_cookie(), max_age=auth_mod.SESSION_SECONDS,
                            httponly=True, samesite="lax", secure=secure, path=f"/s/{code}")
        return response

    app.mount("/s", dispatcher)

    @app.exception_handler(Exception)
    async def boom(request, exc):  # never echo details: they could contain pupil or account data
        log.exception("Unhandled error while serving %s", request.url.path)
        return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500)

    return app
