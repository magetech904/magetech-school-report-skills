"""Local web API for a single school. No login: it only listens on this computer.

All report logic stays in the existing engine; this module validates input, calls it,
and turns every failure into a sentence a school can act on. Tracebacks stay in the
server log, never in the browser.
"""
import io
import json
import logging
import os
import re
import shutil
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from .. import __version__, colors, config, export, importer, naming, pipeline, register
from .. import logo as logo_mod
from . import auth as auth_mod

log = logging.getLogger("magetech_report.web")

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 5 * 1024 * 1024         # pupil list uploads
MAX_LOGO = logo_mod.MAX_BYTES        # logos are normalised, so they can be bigger
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DEFAULT_GRADING = [
    {"min": 70, "grade": "A", "remark": "Excellent"},
    {"min": 60, "grade": "B", "remark": "Very Good"},
    {"min": 50, "grade": "C", "remark": "Good"},
    {"min": 40, "grade": "D", "remark": "Fair"},
    {"min": 0, "grade": "E", "remark": "Poor"},
]
FRIENDLY = {
    "school.name is required": "Please enter the school name.",
    "school.address is required": "Please enter the school address.",
    "school.phones needs at least one number": "Please enter at least one phone number.",
    "academic.session is required": "Please enter the session, for example 2026/2027.",
    "academic.term must be 1, 2 or 3": "Please choose the term.",
    "academic.assessment_style must be auto, one_ca or two_ca": "Please choose how pupils are assessed.",
    "classes must list at least one class": "Please add at least one class.",
    "grading scale is required": "Please set the grading scale.",
    "config still contains REPLACE_WITH_ placeholders": "Some details are still placeholders. Please replace them.",
}


class PupilIn(BaseModel):
    id: str
    name: str
    cls: str
    arm: str


class BuildIn(BaseModel):
    force: bool = False


class PdfIn(BaseModel):
    workbook: str
    pupil_id: str | None = None


def _as_list(value):
    """Turn a form value into a clean list of strings (accepts comma/newline text)."""
    if isinstance(value, str):
        items = re.split(r"[,\n;]", value)
    elif isinstance(value, (list, tuple)):
        items = [str(v) for v in value]
    else:
        return []
    return [item.strip() for item in items if item.strip()]


def _attachment(resp, filename):
    """Set a Content-Disposition header that works for unicode school names."""
    ascii_name = filename.encode("ascii", "ignore").decode().replace('"', "").strip() or "download"
    resp.headers["Content-Disposition"] = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"
    return resp


def _friendly(err):
    """Turn an engine/config problem into one plain sentence."""
    text = str(err)
    if text in FRIENDLY:
        return FRIENDLY[text]
    if text.startswith("colors."):
        return "Please choose valid school colours."
    if "needs at least one arm" in text:
        return "Every class needs at least one arm (for example A, or Upper)."
    if "name is required" in text:
        return "Please enter a name for every class."
    if "duplicate" in text:
        if ":" in text:
            return "A class or arm name is repeated: " + text.split(":")[-1].strip()
        return "A class or arm name is repeated."
    if "grading" in text:
        return "The grading scale must go from the highest score down to 0."
    if "placeholder" in text.lower():
        return "Some details are still placeholders. Please replace them."
    return text


def _image_error(exc):
    """True when the failure came from reading/embedding the logo picture."""
    name = type(exc).__name__.lower()
    module = (getattr(type(exc), "__module__", "") or "").lower()
    text = (str(exc) or "").lower()
    return ("unrecognizedimage" in name or "unrecognized image" in text
            or ("image" in module and ("docx" in module or "openpyxl" in module or "pil" in module)))


def _engine_message(text):
    low = (text or "").lower()
    if "duplicate student" in low or "duplicate pupil" in low:
        return ("Two pupils in the register have the same Student ID. Open the pupil list, remove "
                "the duplicate IDs, then try again.")
    if "capacity" in low or "broadsheet holds" in low:
        return ("A class has more pupils than its class size allows. Raise the class size in "
                "School settings, then try again.")
    if "duplicate target" in low:
        return "Two classes would create the same file. Please give the classes different names."
    if "register is full" in low:
        return "The pupil list is full. Please remove some pupils and try again."
    return ("The files could not be created because the school setup is not valid. Please check "
            "the school details and try again.")


def _action_error(exc):
    """One or two plain sentences describing what the school can do about a failure."""
    if isinstance(exc, logo_mod.LogoError):
        return str(exc)
    if _image_error(exc):
        return ("The school logo could not be used. Please upload the logo again as a PNG or JPG "
                "picture, then create the files.")
    errno = getattr(exc, "errno", None)
    if isinstance(exc, PermissionError) or errno in (5, 13):
        return ("The files could not be saved. If a report file or the pupil register is open "
                "in Excel, close it, then try again. An antivirus program can also block the folder.")
    if errno == 28:
        return "The disk is full. Free some space on this computer, then try again."
    if isinstance(exc, FileNotFoundError):
        return "A file the app needs is missing. Please set up the school again, then create the files."
    if isinstance(exc, OSError):
        return ("The files could not be saved. Check that the disk has free space and that the app's "
                "folder can be written to, then try again.")
    if isinstance(exc, ValueError):
        return _engine_message(str(exc))
    return "The files could not be created. Please try again."


def _failure(exc, what):
    """Log the traceback server-side and return the HTTPException to raise."""
    log.exception("%s failed", what)
    if isinstance(exc, ValueError) and not isinstance(exc, logo_mod.LogoError) and not _image_error(exc):
        return HTTPException(400, _action_error(exc))
    return HTTPException(500, _action_error(exc))


class PasswordGate(BaseHTTPMiddleware):
    """When the app is reachable from outside (tunnel/reverse proxy), one shared password
    protects every API call and download. The login page, auth status and login/logout are open."""

    PUBLIC = {"/login", "/api/auth/status", "/api/login", "/api/logout"}

    def __init__(self, app, store, base_path=""):
        super().__init__(app)
        self.store = store
        self.base_path = base_path.rstrip("/")

    async def dispatch(self, request, call_next):
        path = request.url.path
        if path not in self.PUBLIC and not self.store.cookie_valid(request.cookies.get(auth_mod.COOKIE)):
            if path.startswith("/api/"):
                response = JSONResponse({"detail": "Please enter the access password first."}, status_code=401)
            else:
                response = RedirectResponse(self.base_path + "/login", status_code=307)
        else:
            response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return response


def create_app(workspace, auth=True, base_path="", env_password=True) -> FastAPI:
    """Build the report workspace app.

    ``base_path`` is the URL prefix the app is mounted under (for example ``/s/fahad-memorial``
    in the multi-school portal); the cookie is scoped to it and the login redirect includes it.
    ``env_password`` applies MAGETECH_WEB_PASSWORD on start-up (single-school/local hosting); the
    multi-school portal passes False because each school has its own password.
    """
    ws = Path(workspace).resolve()
    base_path = (base_path or "").rstrip("/")
    cookie_path = base_path or "/"
    (ws / "assets").mkdir(parents=True, exist_ok=True)
    (ws / "output").mkdir(exist_ok=True)
    (ws / "pdf").mkdir(exist_ok=True)
    lock = threading.Lock()

    app = FastAPI(title="Magetech School Reports (local)", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

    # ---- access password (one shared password per workspace) ----
    auth_enabled = bool(auth) and os.environ.get("MAGETECH_AUTH", "").strip().lower() not in ("off", "0", "false", "no")
    store = auth_mod.AuthStore(ws / ".web-auth.json")
    if env_password:
        env_password = os.environ.get("MAGETECH_WEB_PASSWORD", "")
        if env_password:
            try:
                store.ensure_password(env_password)
            except ValueError as exc:
                log.warning("MAGETECH_WEB_PASSWORD ignored: %s", exc)
    if auth_enabled:
        app.add_middleware(PasswordGate, store=store, base_path=base_path)
    # host allow-list: localhost, Cloudflare quick-tunnel hosts and Vercel deployment domains,
    # plus MAGETECH_ALLOWED_HOSTS (for example your own domain on Vercel or a Cloudflare tunnel)
    allowed_hosts = ["127.0.0.1", "localhost", "testserver", "*.trycloudflare.com", "*.vercel.app"]
    for extra_host in re.split(r"[,\s]+", os.environ.get("MAGETECH_ALLOWED_HOSTS", "")):
        if extra_host and extra_host not in allowed_hosts:
            allowed_hosts.append(extra_host)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    cfg_file = ws / "school.config.json"
    out_dir = ws / "output"
    pdf_dir = ws / "pdf"

    # ---------- helpers ----------
    def read_cfg():
        """Read school.config.json; raises when the file is unreadable or corrupt."""
        if not cfg_file.exists():
            return None
        parsed = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("school.config.json is not an object")
        return parsed

    def load_cfg():
        """Tolerant read used by endpoints: a corrupt file behaves like a missing one."""
        try:
            return read_cfg()
        except Exception:
            log.exception("school.config.json could not be read")
            return None

    def save_cfg(cfg):
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    def need_cfg():
        cfg = load_cfg()
        if cfg is None:
            raise HTTPException(409, "Please finish the school setup first.")
        return cfg

    def master_path(cfg):
        return out_dir / naming.master_name(cfg or {})

    def ensure_migrated(cfg):
        """Rename 1.1.x files to the v1.2 names (keeps typed scores)."""
        try:
            naming.migrate(cfg, out_dir)
        except Exception:
            log.exception("Old report files could not be renamed")

    def logo_file():
        return logo_mod.resolve(ws, load_cfg() or {})

    def refresh_cfg_logo(cfg):
        """Point the config at the logo that really exists; persist the repair."""
        before = (cfg.get("school") or {}).get("logo_path") if isinstance(cfg.get("school"), dict) else None
        try:
            found = logo_mod.refresh(cfg, ws)
        except Exception:
            log.exception("The logo path could not be refreshed")
            return None
        after = (cfg.get("school") or {}).get("logo_path") if isinstance(cfg.get("school"), dict) else None
        if after != before:
            try:
                save_cfg(cfg)
            except OSError:
                log.warning("The repaired logo path could not be saved", exc_info=True)
        return found

    def safe_path(rel: str) -> Path:
        p = (ws / rel).resolve()
        ok = p.is_file() and (out_dir.resolve() in p.parents or pdf_dir.resolve() in p.parents)
        if not ok or p.suffix.lower() not in (".xlsx", ".docx", ".pdf"):
            raise HTTPException(404, "File not found.")
        return p

    def _current_file(cfg, name):
        if not isinstance(cfg, dict):
            return False
        sess = naming.session_slug(cfg)
        return (name == naming.master_name(cfg) or naming.tag(cfg) in name
                or (sess in name and ("Pupil List" in name or "Template" in name)))

    def files(cfg):
        res = []
        for p in sorted(out_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".xlsx", ".docx") or p.name.startswith("~"):
                continue
            if p.parent == out_dir and isinstance(cfg, dict) and p.name == naming.master_name(cfg):
                kind = "register"
            elif p.suffix.lower() == ".docx":
                kind = "class_register"
            else:
                kind = "workbook"
            res.append({"path": str(p.relative_to(ws)), "name": p.name,
                        "folder": "" if p.parent == out_dir else p.parent.name,
                        "kind": kind, "size": p.stat().st_size, "current": _current_file(cfg, p.name)})
        if pdf_dir.is_dir():
            for p in sorted(pdf_dir.glob("*.pdf")):
                res.append({"path": str(p.relative_to(ws)), "name": p.name, "folder": "PDF",
                            "kind": "pdf", "size": p.stat().st_size, "current": _current_file(cfg, p.name)})
        return res

    def read_pupils(cfg):
        p = master_path(cfg)
        return register.read_master(p) if p.exists() else []

    def read_upload(data: bytes, limit=MAX_UPLOAD):
        if len(data) > limit:
            raise HTTPException(413, "That file is too big. Please choose a smaller file.")
        return data

    def _rel(paths):
        return [str(Path(p).relative_to(ws)) for p in paths]

    def _sync_result(res):
        return {"synced": [{"path": str(Path(p).relative_to(ws)), "pupils": n} for p, n in res["synced"]],
                "unplaced": [{"id": s["id"], "name": s["name"], "class": s["class"], "arm": s["arm"]} for s in res["unassigned"]],
                "registers": [str(Path(p).relative_to(ws)) for p in res.get("registers", [])]}

    # ---------- state ----------
    def _state_payload(cfg, extra_warning=None):
        notes = [extra_warning] if extra_warning else []
        if isinstance(cfg, dict):
            incomplete = (not isinstance(cfg.get("classes"), list) or not cfg.get("classes")
                          or not isinstance(cfg.get("academic"), dict) or not cfg.get("academic")
                          or not isinstance(cfg.get("school"), dict) or not cfg.get("school")
                          or not isinstance(cfg.get("colors"), dict)
                          or not isinstance(cfg.get("grading"), list) or not cfg.get("grading"))
            if incomplete:
                notes.append("Your school setup is incomplete. Please finish the school setup in School setup and save it.")
        pupils = []
        if isinstance(cfg, dict):
            ensure_migrated(cfg)
            try:
                pupils = read_pupils(cfg)
            except Exception:
                log.exception("The master register could not be read")
                notes.append("The pupil list could not be read. Open the pupil register file in Excel and check it.")

        classes = [c for c in cfg.get("classes") or [] if isinstance(c, dict)] if isinstance(cfg, dict) else []
        known = set()
        for c in classes:
            arms = c.get("arms")
            if isinstance(arms, (list, tuple)):
                for arm in arms:
                    known.add((str(c.get("name", "")).lower(), str(arm).lower()))
        per_arm, unplaced = {}, 0
        for s in pupils:
            key = (str(s.get("class", "")).lower(), str(s.get("arm", "")).lower())
            label = f"{s.get('class', '')}|{s.get('arm', '')}"
            if key in known:
                per_arm[label] = per_arm.get(label, 0) + 1
            else:
                unplaced += 1

        arms, class_list = [], []
        if isinstance(cfg, dict):
            for c in classes:
                cname = str(c.get("name", ""))
                carms = [str(a) for a in (c.get("arms") or [])]
                folder = naming.class_folder(cfg, cname)
                reg_path = out_dir / folder / naming.class_register_name(cfg, cname)
                reg_rel = naming.class_register_rel(cfg, cname) if reg_path.exists() else None
                ready = 0
                for arm in carms:
                    wbp = out_dir / folder / naming.workbook_name(cfg, cname, arm)
                    exists = wbp.exists()
                    if exists:
                        ready += 1
                    arms.append({"class": cname, "arm": arm, "pupils": per_arm.get(f"{cname}|{arm}", 0),
                                 "folder": folder,
                                 "workbook": str(wbp.relative_to(ws)) if exists else None,
                                 "class_register": reg_rel})
                class_list.append({"name": cname, "arms": carms,
                                   "pupils": sum(per_arm.get(f"{cname}|{arm}", 0) for arm in carms),
                                   "register": reg_rel, "workbooks": ready, "workbook_count": len(carms)})

        try:
            listed = files(cfg)
        except Exception:
            log.exception("The output files could not be listed")
            notes.append("The file list could not be read. Refresh the page to try again.")
            listed = []
        try:
            has_logo = logo_file() is not None
        except Exception:
            log.exception("The school logo could not be found")
            has_logo = False

        recent = []
        if pupils:
            indexed = list(enumerate(pupils))
            indexed.sort(key=lambda t: (t[1].get("date_added") or "", t[0]), reverse=True)
            for _, s in indexed[:5]:
                recent.append({"id": s["id"], "name": s["name"], "class": s["class"], "arm": s["arm"],
                               "date_added": s.get("date_added") or "",
                               "placed": (s["class"].lower(), s["arm"].lower()) in known})

        payload = {"version": __version__, "workspace": str(ws), "configured": isinstance(cfg, dict), "config": cfg,
                   "classes": class_list, "arms": arms, "has_logo": has_logo, "pupils": len(pupils),
                   "per_arm": per_arm, "unplaced": unplaced, "files": listed, "recent_pupils": recent,
                   "can_print_pdf": bool(shutil.which("soffice") or shutil.which("libreoffice")),
                   "default_grading": DEFAULT_GRADING}
        if isinstance(cfg, dict):
            payload["names"] = {"master": naming.master_rel(cfg), "template": naming.template_filename(cfg),
                                "pupil_list": naming.pupil_list_filename(cfg), "zip": naming.zip_filename(cfg),
                                "tag": naming.tag(cfg)}
        if notes:
            payload["warning"] = " ".join(dict.fromkeys(notes))
        return payload

    @app.get("/api/state")
    def state():
        warning = None
        cfg = None
        try:
            cfg = read_cfg()
        except Exception:
            log.exception("school.config.json could not be read")
            warning = "Your school settings could not be read. Please fill in the school setup again."
        try:
            return _state_payload(cfg, warning)
        except Exception:
            log.exception("The app state could not be prepared")
            try:
                return _state_payload(None, "The app could not read your files. Please close any program "
                                            "that is using them, then refresh this page.")
            except Exception:
                return {"version": __version__, "workspace": str(ws), "configured": False, "config": None,
                        "classes": [], "arms": [], "files": [], "recent_pupils": [], "has_logo": False,
                        "pupils": 0, "per_arm": {}, "unplaced": 0, "can_print_pdf": False,
                        "default_grading": DEFAULT_GRADING,
                        "warning": "The app could not read your files. Please refresh this page."}

    # ---------- setup ----------
    @app.post("/api/logo")
    async def upload_logo(file: UploadFile = File(...)):
        data = read_upload(await file.read(), MAX_LOGO)
        try:
            info = logo_mod.ingest(data, ws / "assets")
        except logo_mod.LogoError as exc:
            raise HTTPException(400, str(exc))
        except Exception:
            log.exception("The uploaded logo could not be normalised")
            raise HTTPException(400, logo_mod.MESSAGE_NOT_PICTURE)
        # Keep the saved config in step with the file that now exists.
        try:
            cfg = load_cfg()
            if cfg is not None:
                cfg.setdefault("school", {})
                if isinstance(cfg["school"], dict):
                    cfg["school"]["logo_path"] = info["path"]
                    save_cfg(cfg)
        except OSError:
            log.warning("The logo path could not be saved to the config", exc_info=True)
        picked = colors.suggest(ws / info["path"])
        return {"ok": True, "path": info["path"], "width": info["width"], "height": info["height"], "colors": picked}

    @app.get("/api/logo")
    def get_logo():
        p = logo_file()
        if not p:
            raise HTTPException(404, "No logo has been added yet.")
        return FileResponse(p, headers={"Cache-Control": "no-store"})

    @app.delete("/api/logo")
    def delete_logo():
        removed = logo_mod.remove(ws / "assets")
        try:
            cfg = load_cfg()
            if cfg is not None and isinstance(cfg.get("school"), dict):
                cfg["school"].pop("logo_path", None)
                save_cfg(cfg)
        except OSError:
            log.warning("The school config could not be updated after removing the logo", exc_info=True)
        return {"ok": True, "removed": removed}

    @app.post("/api/config")
    def save_config(body: dict):
        cfg = dict(body or {})
        local = []   # already-plain sentences written here (never re-mangled by _friendly)

        def as_dict(key):
            value = cfg.get(key)
            if not isinstance(value, dict):
                value = {}
            cfg[key] = value
            return value

        school = as_dict("school")
        as_dict("colors")
        as_dict("academic")
        as_dict("staff")

        phones = school.get("phones") or []
        if isinstance(phones, str):
            phones = re.split(r"[,\n;]", phones)
        if not isinstance(phones, (list, tuple)):
            phones = []
        school["phones"] = [str(p).strip() for p in phones if str(p).strip()]

        raw_classes = cfg.get("classes")
        raw_classes = raw_classes if isinstance(raw_classes, list) else []
        classes = []
        for entry in raw_classes:
            if not isinstance(entry, dict):
                local.append("Please give every class a name and at least one arm.")
                continue
            name = str(entry.get("name", "")).strip()
            arms = _as_list(entry.get("arms"))
            if name and not re.search(r"[0-9A-Za-z]", name):
                local.append("A class name needs at least one letter or number (for example JSS 1).")
            if len(name) > 40:
                local.append("Class names must be 40 characters or fewer.")
            label = name or "a class"
            for arm in arms:
                if not re.search(r"[0-9A-Za-z]", arm):
                    local.append(f"An arm name in {label} needs at least one letter or number.")
                elif len(arm) > 40:
                    local.append(f"Arm names in {label} must be 40 characters or fewer.")
            classes.append({"name": name, "arms": arms})
        cfg["classes"] = classes

        raw_subs = cfg.get("subjects")
        raw_subs = raw_subs if isinstance(raw_subs, dict) else {}
        subs = {}
        for c in classes:
            name = c["name"]
            names = _as_list(raw_subs.get(name))
            subs[name] = names
            if not name:
                continue
            if not names:
                local.append(f"Please add the subjects for {name}.")
            elif len({n.lower() for n in names}) != len(names):
                local.append(f"A subject is repeated in {name}.")
        cfg["subjects"] = subs

        cap, cap_ok = None, False
        try:
            number = float(cfg.get("arm_capacity", 40))
            if number.is_integer():
                cap, cap_ok = int(number), True
        except (TypeError, ValueError):
            pass
        if not cap_ok or not 5 <= cap <= 200:
            local.append("The class size must be a whole number between 5 and 200.")
            cap = 40
        cfg["arm_capacity"] = cap

        raw_grading = cfg.get("grading")
        grading = []
        for row in (raw_grading if isinstance(raw_grading, list) else []):
            if not isinstance(row, dict):
                local.append("Each row of the grading scale needs a lowest mark, a grade and a remark.")
                continue
            try:
                minimum = float(row.get("min"))
            except (TypeError, ValueError):
                local.append("The lowest mark on the grading scale must be a number between 0 and 100.")
                continue
            if not 0 <= minimum <= 100:
                local.append("The lowest mark on the grading scale must be a number between 0 and 100.")
                continue
            if minimum == int(minimum):
                minimum = int(minimum)
            grading.append({"min": minimum, "grade": str(row.get("grade", "")).strip(),
                            "remark": str(row.get("remark", "")).strip()})
        grading.sort(key=lambda g: -g["min"])
        cfg["grading"] = grading

        # Point logo_path at the file that actually exists (or drop a stale path).
        try:
            found = logo_mod.resolve(ws, cfg)
        except Exception:
            found = None
        if found is None:
            cfg["school"].pop("logo_path", None)
        else:
            cfg["school"]["logo_path"] = logo_mod.relative(found, ws)

        # Engine messages get translated to plain sentences; our own ones are already plain.
        messages = list(dict.fromkeys(local + [_friendly(e) for e in config.validate(cfg)]))
        if messages:
            return JSONResponse({"errors": messages}, status_code=422)
        try:
            save_cfg(cfg)
        except OSError:
            log.exception("school.config.json could not be saved")
            raise HTTPException(500, "The school details could not be saved. Check that the app's "
                                     "folder can be written to, then try again.")
        return {"ok": True}

    # ---------- build / sync ----------
    @app.post("/api/build")
    def build(body: BuildIn):
        cfg = need_cfg()
        with lock:
            try:
                refresh_cfg_logo(cfg)
                created, skipped = pipeline.build_real(cfg, out_dir, ws, force=body.force)
                students = read_pupils(cfg)
                if students:
                    res = pipeline.sync_all(cfg, out_dir, ws)
                else:
                    # Nothing to sync: rebuilding every register would only double the wait.
                    res = {"synced": [], "missing": [], "unassigned": [], "registers": []}
                regs = [str(p.relative_to(ws)) for p in pipeline.class_register_paths(cfg, out_dir) if p.exists()]
                master_rel = str(master_path(cfg).relative_to(ws))
            except Exception as exc:
                raise _failure(exc, "Build")
        payload = {"created": _rel(created), "kept": _rel(skipped), "master": master_rel}
        payload.update(_sync_result(res))
        payload["registers"] = regs
        return payload

    @app.post("/api/sync")
    def sync():
        cfg = need_cfg()
        with lock:
            try:
                refresh_cfg_logo(cfg)
                res = pipeline.sync_all(cfg, out_dir, ws)
            except Exception as exc:
                raise _failure(exc, "Sync")
        return {"missing": _rel(res["missing"]), **_sync_result(res)}

    # ---------- pupils ----------
    @app.get("/api/register/template")
    def template():
        cfg = need_cfg()
        ensure_migrated(cfg)
        buffer = io.BytesIO()
        try:
            register.build_template(cfg, buffer)
        except Exception as exc:
            raise _failure(exc, "Template")
        resp = Response(content=buffer.getvalue(), media_type=XLSX_MIME)
        return _attachment(resp, naming.template_filename(cfg))

    @app.get("/api/register/export")
    def export_pupil_list():
        cfg = need_cfg()
        ensure_migrated(cfg)
        buffer = io.BytesIO()
        try:
            register.build_pupil_list(cfg, read_pupils(cfg), buffer)
        except Exception as exc:
            raise _failure(exc, "Pupil list export")
        resp = Response(content=buffer.getvalue(), media_type=XLSX_MIME)
        return _attachment(resp, naming.pupil_list_filename(cfg))

    async def _parse(file, default_class, default_arm):
        cfg = need_cfg()
        ensure_migrated(cfg)
        data = read_upload(await file.read())
        try:
            rows = importer.read(data, file.filename)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except Exception:
            log.exception("The pupil file could not be read")
            raise HTTPException(400, "That file could not be read. Please use the Excel template "
                                     "or a CSV file.")
        good, problems = importer.check(rows, cfg, default_class, default_arm)
        return cfg, rows, good, problems

    @app.post("/api/register/preview")
    async def preview(file: UploadFile = File(...), default_class: str = Form(""), default_arm: str = Form("")):
        cfg, rows, good, problems = await _parse(file, default_class, default_arm)
        have = {s["id"] for s in read_pupils(cfg)}
        return {"total": len(rows), "ok": len(good), "will_update": sum(1 for g in good if g["id"] in have),
                "will_add": sum(1 for g in good if g["id"] not in have), "problems": problems[:200],
                "problem_count": len(problems), "sample": good[:8]}

    @app.post("/api/register/import")
    async def import_pupils(file: UploadFile = File(...), default_class: str = Form(""), default_arm: str = Form("")):
        cfg, rows, good, problems = await _parse(file, default_class, default_arm)
        if not good:
            raise HTTPException(400, "There are no valid pupils to add. Check the problems list.")
        with lock:
            try:
                master = master_path(cfg)
                if not master.exists():
                    register.build_master(cfg, [], master)
                added, updated = register.merge_into_master(master, good)
                res = _sync_result(pipeline.sync_all(cfg, out_dir, ws))
            except Exception as exc:
                raise _failure(exc, "Pupil import")
        return {"added": added, "updated": updated, "skipped": len(problems), **res}

    @app.post("/api/pupils")
    def add_pupil(p: PupilIn):
        cfg = need_cfg()
        ensure_migrated(cfg)
        good, problems = importer.check([{"id": p.id.strip(), "name": p.name.strip(), "class": p.cls, "arm": p.arm}], cfg)
        if problems:
            raise HTTPException(400, f"Cannot add this pupil: {problems[0]['issue']}.")
        with lock:
            try:
                master = master_path(cfg)
                if not master.exists():
                    register.build_master(cfg, [], master)
                added, updated = register.merge_into_master(master, good)
                res = _sync_result(pipeline.sync_all(cfg, out_dir, ws))
            except Exception as exc:
                raise _failure(exc, "Adding a pupil")
        return {"added": added, "updated": updated, **res}

    @app.get("/api/pupils")
    def list_pupils(q: str = "", limit: int = 100):
        cfg = load_cfg()
        if not isinstance(cfg, dict):
            return {"total": 0, "pupils": []}
        ensure_migrated(cfg)
        q = q.strip().lower()
        try:
            rows = read_pupils(cfg)
        except Exception:
            log.exception("The pupil list could not be read")
            raise HTTPException(500, "The pupil list could not be read. Please refresh the page and try again.")
        rows = [s for s in rows if not q or q in s["name"].lower() or q in s["id"].lower()]
        return {"total": len(rows), "pupils": rows[:max(1, min(limit, 500))]}

    # ---------- files and printing ----------
    @app.get("/api/download")
    def download(path: str):
        p = safe_path(path)
        return FileResponse(p, filename=p.name)

    @app.get("/api/download/all")
    def download_all():
        cfg = need_cfg()
        ensure_migrated(cfg)
        items = []
        master = master_path(cfg)
        if master.exists():
            items.append((master, master.name))
        for c in cfg.get("classes", []):
            cname = c.get("name", "")
            folder = naming.class_folder(cfg, cname)
            for arm in c.get("arms", []):
                p = out_dir / folder / naming.workbook_name(cfg, cname, arm)
                if p.exists():
                    items.append((p, f"{folder}/{p.name}"))
            reg = out_dir / folder / naming.class_register_name(cfg, cname)
            if reg.exists():
                items.append((reg, f"{folder}/{reg.name}"))
        if not items:
            raise HTTPException(404, "There are no files to download yet. Create the class files first.")
        buffer = io.BytesIO()
        try:
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for path, arcname in items:
                    zf.write(path, arcname)
        except OSError as exc:
            raise _failure(exc, "ZIP download")
        resp = Response(content=buffer.getvalue(), media_type="application/zip")
        return _attachment(resp, naming.zip_filename(cfg))

    @app.post("/api/pdf")
    def make_pdf(body: PdfIn):
        if not (shutil.which("soffice") or shutil.which("libreoffice")):
            raise HTTPException(501, "To print as PDF, LibreOffice must be installed on this computer. You can still print straight from Excel.")
        cfg = need_cfg()
        ensure_migrated(cfg)
        wb = safe_path(body.workbook)
        if wb.suffix.lower() != ".xlsx":
            raise HTTPException(400, "Choose a class workbook.")
        match = naming.arm_for_workbook(cfg, str(body.workbook).replace("\\", "/"))
        if not match:
            raise HTTPException(400, "Choose a class workbook.")
        cname, arm = match
        try:
            if body.pupil_id:
                found = next((s for s in read_pupils(cfg) if s["id"] == body.pupil_id), None)
                pname = found["name"] if found else body.pupil_id
                pdf = export.print_pdf(wb, pdf_dir, sheets=("Report",), pupil_id=body.pupil_id,
                                       out_name=naming.pdf_report_name(cfg, cname, arm, pupil_name=pname))
            else:
                pdf = export.print_pdf(wb, pdf_dir, out_name=naming.pdf_both_name(cfg, cname, arm))
        except Exception:
            log.exception("Could not make the PDF")
            raise HTTPException(500, "Could not make the PDF. Please try again.")
        return {"path": str(pdf.relative_to(ws)), "name": pdf.name}

    # ---------- access password / login ----------
    login_fails = {}  # client id -> {"count": n, "until": epoch}

    def _local_request(request):
        """True when the request arrived on this computer's own localhost address."""
        host = (request.headers.get("host") or "").split(":")[0].strip().lower()
        return host in ("127.0.0.1", "localhost", "testserver")

    def _client_key(request):
        return (request.headers.get("cf-connecting-ip")
                or (request.client.host if request.client else "")
                or request.headers.get("x-forwarded-for", "?")).strip()

    @app.get("/login")
    def login_page():
        return FileResponse(STATIC / "login.html", headers={"Cache-Control": "no-store"})

    @app.get("/api/auth/status")
    def auth_status(request: Request):
        configured = store.configured
        token = request.cookies.get(auth_mod.COOKIE)
        return {"configured": configured,
                "authenticated": bool(configured and store.cookie_valid(token)),
                "can_create": bool((not configured) and _local_request(request))}

    @app.post("/api/login")
    async def login(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        password = str(body.get("password") or "")
        confirm = body.get("confirm")
        key = _client_key(request)
        now = time.time()
        record = login_fails.get(key)
        if record and record.get("until", 0) > now:
            wait = int(record["until"] - now) + 1
            raise HTTPException(429, f"Too many attempts. Please wait {wait} seconds and try again.")
        if not store.configured:
            # Only the owner at the computer itself can create the first password.
            if not _local_request(request):
                raise HTTPException(403, "The access password has not been set yet. Please ask the owner to open the app on the computer that runs it and set the password there.")
            if not password:
                raise HTTPException(400, "Please choose an access password.")
            if confirm is not None and password != str(confirm):
                raise HTTPException(400, "The two passwords do not match.")
            try:
                store.set_password(password)
            except ValueError as exc:
                raise HTTPException(400, str(exc))
        elif not store.verify(password):
            count = (record or {}).get("count", 0) + 1
            if count >= 5:
                login_fails[key] = {"count": count, "until": now + 60}
                raise HTTPException(429, "Too many attempts. Please wait a minute and try again.")
            login_fails[key] = {"count": count, "until": 0}
            raise HTTPException(401, "That password is not correct.")
        login_fails.pop(key, None)
        secure = (request.url.scheme == "https"
                  or (request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https"))
        response = JSONResponse({"ok": True})
        response.set_cookie(auth_mod.COOKIE, store.make_cookie(), max_age=auth_mod.SESSION_SECONDS,
                            httponly=True, samesite="lax", secure=secure, path=cookie_path)
        return response

    @app.post("/api/logout")
    def logout():
        response = JSONResponse({"ok": True})
        response.delete_cookie(auth_mod.COOKIE, path=cookie_path)
        return response

    # ---------- page ----------
    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    @app.exception_handler(Exception)
    async def boom(request, exc):  # never echo details: they could contain pupil data
        log.exception("Unhandled error while serving %s", request.url.path)
        return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500)

    return app
