"""Vercel deployment support: keep the workspace in a private Vercel Blob store.

Vercel Functions have no persistent disk: only a temporary folder that can disappear between
requests. This module keeps the app itself unchanged and mirrors the whole workspace
(``school.config.json``, logo, ``output/`` Excel/Word files, PDFs and ``.web-auth.json``) to a
**private** Vercel Blob store before and after every request.

A request runs in this order: pull the workspace from Blob -> run the FastAPI app on the local
temporary copy -> push only the files that changed (and delete the ones removed) -> send the
response. The password gate, file naming and report engine are untouched.

Limitations: two requests handled by different serverless instances at the same instant can
overwrite each other's changes (the app shows busy states so people normally wait). The Vercel
Blob Python SDK needs the ``vercel`` package (listed in ``requirements.txt``) and a private store
connected to the project.

Reads always go to origin storage with a ``?cache=0`` delivery URL (see ``fresh_get``): Vercel
Blob caches files, and an overwritten file can stay stale for up to 60 seconds otherwise.
"""
import asyncio
import hashlib
import logging
import os
import shutil
import tempfile
import weakref
from pathlib import Path
from urllib.parse import quote

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

log = logging.getLogger("magetech_report.cloud")

AUTH_FILE = ".web-auth.json"
PREFIX = "workspace/"
ACCESS = "private"

_EXT_TYPES = {
    ".json": "application/json",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

# One lock per event loop so two requests on the same warm instance never swap the workspace
# from under each other.
_locks = weakref.WeakKeyDictionary()


def _content_type(rel):
    return _EXT_TYPES.get(Path(rel).suffix.lower(), "application/octet-stream")


def delivery_store_id():
    """The Blob store id used in private delivery URLs (a leading ``store_`` is stripped)."""
    raw = (os.environ.get("BLOB_STORE_ID") or "").strip()
    if not raw:
        token = (os.environ.get("BLOB_READ_WRITE_TOKEN") or os.environ.get("VERCEL_BLOB_READ_WRITE_TOKEN") or "").strip()
        if token.startswith("vercel_blob_rw_"):
            raw = token[len("vercel_blob_rw_"):].partition("_")[0]
    return raw.removeprefix("store_").strip()


async def fresh_get(blob, pathname, access=ACCESS, store_id=None):
    """Read a blob straight from origin storage, never a stale CDN copy.

    Vercel Blob caches reads; after an overwrite a read can return the old file for up to 60
    seconds. The JS SDK bypasses that with ``useCache: false``, which appends ``?cache=0`` to the
    private delivery URL. The Python SDK has no such option, but it accepts a delivery URL and
    keeps the query string, so the same URL is built here. If the store id is not known, fall back
    to the plain pathname read.
    """
    store = (store_id if store_id is not None else delivery_store_id()).strip().removeprefix("store_")
    if store:
        url = "https://%s.%s.blob.vercel-storage.com/%s?cache=0" % (store.lower(), access, quote(pathname, safe="/"))
        return await blob.get_blob(url, access=access)
    return await blob.get_blob(pathname, access=access)


def _hash_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def default_workspace():
    return Path(os.environ.get("MAGETECH_CLOUD_WORKSPACE") or (Path(tempfile.gettempdir()) / "magetech_cloud_workspace"))


class BlobWorkspaceMiddleware(BaseHTTPMiddleware):
    """Mirror the local workspace to/from a private Vercel Blob store around each request."""

    def __init__(self, app, workspace, blob_module, access=ACCESS, prefix=PREFIX):
        super().__init__(app)
        self.workspace = Path(workspace)
        self.blob = blob_module
        self.access = access
        self.prefix = prefix
        self._baseline = {}
        self._remote = set()

    async def _pull(self):
        ws = self.workspace
        ws.mkdir(parents=True, exist_ok=True)
        remote = set()
        async for item in self.blob.query_blobs(prefix=self.prefix):
            name = getattr(item, "pathname", "") or ""
            if name.startswith(self.prefix) and not name.endswith("/"):
                remote.add(name)

        # Clear the temporary workspace (except an auth file created from MAGETECH_WEB_PASSWORD
        # before the first upload, which the owner just set on a brand-new store).
        for child in list(ws.iterdir()):
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                if child.name == AUTH_FILE and (self.prefix + AUTH_FILE) not in remote:
                    continue
                try:
                    child.unlink()
                except OSError:
                    pass

        for name in sorted(remote):
            rel = name[len(self.prefix):]
            if not rel:
                continue
            parts = Path(rel).parts
            if any(part in ("..", ".") or part == "" for part in parts):
                continue
            dest = ws / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            result = await fresh_get(self.blob, name, self.access)
            dest.write_bytes(result.body)

        for d in ("assets", "output", "pdf"):
            (ws / d).mkdir(exist_ok=True)

        baseline, local = {}, {}
        for p in ws.rglob("*"):
            if p.is_file():
                rel = p.relative_to(ws).as_posix()
                local[rel] = p
                baseline[rel] = _hash_file(p) if (self.prefix + rel) in remote else None
        self._baseline = baseline
        self._remote = remote

    async def _push(self):
        ws = self.workspace
        local = {p.relative_to(ws).as_posix(): p for p in ws.rglob("*") if p.is_file()}
        for rel, path in local.items():
            digest = _hash_file(path)
            if self._baseline.get(rel) == digest:
                continue  # unchanged since we pulled it
            await self.blob.put_blob(
                self.prefix + rel, path.read_bytes(), access=self.access,
                allow_overwrite=True, content_type=_content_type(rel),
                cache_control_max_age=0,  # never serve a stale copy after a change
            )
        gone = [name for name in self._remote if name[len(self.prefix):] not in local]
        if gone:
            await self.blob.delete_blob(gone)

    async def dispatch(self, request, call_next):
        loop = asyncio.get_running_loop()
        lock = _locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            _locks[loop] = lock
        async with lock:
            try:
                await self._pull()
            except Exception:
                log.exception("The cloud workspace could not be read from Vercel Blob")
                return JSONResponse({"detail": "The cloud workspace could not be read. Please try again."}, status_code=503)
            try:
                response = await call_next(request)
                await self._push()
                return response
            except Exception:
                log.exception("The cloud workspace could not be saved to Vercel Blob")
                return JSONResponse({"detail": "The change could not be saved to cloud storage. Please try again."}, status_code=500)


def create_vercel_app(blob_module=None, workspace=None, access=ACCESS, prefix=PREFIX):
    """Build the app for Vercel: normal FastAPI app + private Blob workspace mirroring."""
    from .app import create_app

    ws = Path(workspace) if workspace else default_workspace()
    ws.mkdir(parents=True, exist_ok=True)
    if blob_module is None:
        from vercel import blob as blob_module  # installed on Vercel via requirements.txt
    app = create_app(ws)
    # Added last, so it wraps the whole app (TrustedHost, password gate and all routes).
    app.add_middleware(BlobWorkspaceMiddleware, workspace=str(ws), blob_module=blob_module,
                       access=access, prefix=prefix)
    return app
