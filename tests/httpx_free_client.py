"""A tiny stdlib-only ASGI test client.

``fastapi.testclient`` needs ``httpx``, which is not installed in this offline
environment (and must not become a dependency).  This module drives the ASGI app
directly with ``asyncio`` and offers the small subset of the TestClient API the
web tests use:

    client = TestClient(app, base_url="http://127.0.0.1")
    r = client.get("/api/state")
    r = client.get("/api/download", params={"path": "output/Grade1A.xlsx"})
    r = client.post("/api/config", json={...})
    r = client.post("/api/logo", files={"file": ("logo.png", data)})
    r = client.post("/api/register/preview",
                    files={"file": ("p.xlsx", data)}, data={"default_arm": "B"})
    r.status_code   r.text   r.content   r.json()   r.headers["content-disposition"]

Notes
-----
* The HTTP ``Host`` header is taken from ``base_url`` so the app's
  TrustedHostMiddleware accepts ``127.0.0.1``/``localhost`` and rejects
  ``evil.example`` exactly as it would behind uvicorn.
* An unhandled exception in the app is *not* re-raised (like uvicorn and like
  TestClient(raise_server_exceptions=False)): the already-sent response is
  returned and the exception is exposed on ``response.exception`` for debugging.
  That mirrors what a school would actually see in the browser for a 500.
"""
from __future__ import annotations

import asyncio
import io
import json
import mimetypes
import uuid
from urllib.parse import urlencode, urlsplit

__all__ = ["TestClient", "Response", "Headers"]

_UNSET = object()


class Headers:
    """Case-insensitive, read-only-ish headers container."""

    def __init__(self, items=()):
        self._data = {}
        for key, value in items:
            self._data.setdefault(key.lower(), []).append(value)

    def __getitem__(self, key):
        return self._data[key.lower()][0]

    def __contains__(self, key):
        return key.lower() in self._data

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def get(self, key, default=None):
        values = self._data.get(key.lower())
        return values[0] if values else default

    def getlist(self, key):
        return list(self._data.get(key.lower(), ()))

    def items(self):
        return [(key, values[0]) for key, values in self._data.items()]

    def keys(self):
        return self._data.keys()

    def __repr__(self):
        return "Headers({!r})".format(dict(self.items()))


class Response:
    def __init__(self, method, url, status_code, headers, content, exception=None):
        self.method = method
        self.url = url
        self.status_code = status_code
        self.headers = Headers(headers)
        self.content = content
        self.exception = exception

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        return json.loads(self.content.decode("utf-8"))

    def __repr__(self):
        return "<Response [{}] {}>".format(self.status_code, self.url)


def _encode_multipart(fields, files):
    """Return (body, content_type). files: {field: (filename, data[, ctype])}."""
    boundary = "----QaClient" + uuid.uuid4().hex
    out = io.BytesIO()

    def write(text):
        out.write(text.encode("utf-8") if isinstance(text, str) else text)

    for key, value in fields.items():
        values = value if isinstance(value, (list, tuple)) else [value]
        for item in values:
            write("--{}\r\n".format(boundary))
            write('Content-Disposition: form-data; name="{}"\r\n\r\n'.format(key))
            write(str(item))
            write("\r\n")

    for field, spec in files.items():
        filename, data, ctype = _normalise_file(field, spec)
        write("--{}\r\n".format(boundary))
        write('Content-Disposition: form-data; name="{}"; filename="{}"\r\n'.format(field, filename))
        write("Content-Type: {}\r\n\r\n".format(ctype))
        write(data)
        write("\r\n")

    write("--{}--\r\n".format(boundary))
    return out.getvalue(), "multipart/form-data; boundary={}".format(boundary)


def _normalise_file(field, spec):
    filename, data, ctype = None, spec, None
    if isinstance(spec, tuple):
        if len(spec) == 2:
            filename, data = spec
        elif len(spec) == 3:
            filename, data, ctype = spec
        elif len(spec) == 4:  # (filename, data, content_type, headers)
            filename, data, ctype = spec[0], spec[1], spec[2]
        else:
            raise ValueError("files[{}] must be a 2, 3 or 4-tuple".format(field))
    if data is None:
        data = b""
    if hasattr(data, "read"):
        data = data.read()
    if isinstance(data, str):
        data = data.encode("utf-8")
    if filename is None:
        filename = "upload.bin"
    if not isinstance(filename, str):
        filename = str(filename)
    if not ctype:
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return filename, data, ctype


class TestClient:
    def __init__(self, app, base_url="http://127.0.0.1", raise_server_exceptions=False):
        self.app = app
        self.base_url = base_url.rstrip("/")
        self.raise_server_exceptions = raise_server_exceptions

    # -- public helpers -------------------------------------------------
    def get(self, path, params=None, headers=None):
        return self.request("GET", path, params=params, headers=headers)

    def delete(self, path, params=None, headers=None):
        return self.request("DELETE", path, params=params, headers=headers)

    def head(self, path, params=None, headers=None):
        return self.request("HEAD", path, params=params, headers=headers)

    def post(self, path, json=_UNSET, data=None, files=None, params=None, headers=None):
        return self.request("POST", path, json=json, data=data, files=files,
                            params=params, headers=headers)

    def put(self, path, json=_UNSET, data=None, files=None, params=None, headers=None):
        return self.request("PUT", path, json=json, data=data, files=files,
                            params=params, headers=headers)

    def patch(self, path, json=_UNSET, data=None, files=None, params=None, headers=None):
        return self.request("PATCH", path, json=json, data=data, files=files,
                            params=params, headers=headers)

    def request(self, method, path, json=_UNSET, data=None, files=None, params=None,
                headers=None, content=None):
        url, body, merged_headers = self._prepare(method, path, json, data, files,
                                                  params, headers, content)
        return self._send(method, url, body, merged_headers)

    # -- internals ------------------------------------------------------
    def _prepare(self, method, path, json_body, data, files, params, headers, content):
        url = self.base_url + "/" + path.lstrip("/")
        parts = urlsplit(url)
        query = parts.query
        if params:
            extra = urlencode(params, doseq=True)
            query = query + "&" + extra if query else extra
        url = parts._replace(query=query).geturl()

        out_headers = {"Host": parts.netloc}
        if headers:
            out_headers.update({str(k): str(v) for k, v in headers.items()})

        body = content if content is not None else b""
        if json_body is not _UNSET:
            body = json.dumps(json_body).encode("utf-8")
            out_headers.setdefault("Content-Type", "application/json")
        elif files is not None:
            body, ctype = _encode_multipart(data or {}, files)
            out_headers["Content-Type"] = ctype
        elif data is not None:
            if isinstance(data, dict):
                body = urlencode(data, doseq=True).encode("utf-8")
                out_headers.setdefault("Content-Type",
                                       "application/x-www-form-urlencoded")
            elif isinstance(data, str):
                body = data.encode("utf-8")
            elif isinstance(data, (bytes, bytearray)):
                body = bytes(data)
        if body:
            out_headers["Content-Length"] = str(len(body))
        return url, body, out_headers

    def _send(self, method, url, body, headers):
        parts = urlsplit(url)
        path = parts.path or "/"
        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": parts.scheme or "http",
            "path": path,
            "raw_path": path.encode("utf-8"),
            "query_string": parts.query.encode("utf-8"),
            "root_path": "",
            "headers": [(k.lower().encode("latin-1"), v.encode("latin-1"))
                        for k, v in headers.items()],
            "client": ("127.0.0.1", 12345),
            "server": (parts.hostname or "127.0.0.1", parts.port or 80),
            "state": {},
        }
        state = {"delivered": False, "finished": None}
        events = []

        async def receive():
            if not state["delivered"]:
                state["delivered"] = True
                return {"type": "http.request", "body": body, "more_body": False}
            # ASGI servers keep the request open until the response is finished;
            # Starlette's FileResponse (spec < 2.4) waits for http.disconnect here.
            try:
                await asyncio.wait_for(state["finished"].wait(), timeout=120)
            except asyncio.TimeoutError:  # pragma: no cover - defensive
                pass
            return {"type": "http.disconnect"}

        async def send(message):
            events.append(message)
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                state["finished"].set()

        async def call():
            state["finished"] = asyncio.Event()
            await self.app(scope, receive, send)

        exception = None
        try:
            asyncio.run(call())
        except Exception as exc:  # pragma: no cover - surfaced on response
            if self.raise_server_exceptions:
                raise
            exception = exc

        status = 500
        raw_headers = []
        chunks = []
        for event in events:
            if event["type"] == "http.response.start":
                status = event["status"]
                raw_headers = list(event.get("headers", []))
            elif event["type"] == "http.response.body":
                chunks.append(event.get("body", b""))
        decoded = [(k.decode("latin-1"), v.decode("latin-1")) for k, v in raw_headers]
        return Response(method, url, status, decoded, b"".join(chunks), exception)
