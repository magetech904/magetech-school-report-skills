"""Local web API for a single school. No login: it only listens on this computer.

All report logic stays in the existing engine; this module validates input and calls it."""
import json
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .. import __version__, colors, config, export, importer, pipeline, register, scaffold, terms

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 5 * 1024 * 1024
MAX_LOGO = 3 * 1024 * 1024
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
    "classes must list at least one class": "Please add at least one class.",
    "grading scale is required": "Please set the grading scale.",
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


def _friendly(err):
    if err in FRIENDLY:
        return FRIENDLY[err]
    if err.startswith("colors."):
        return "Please choose valid school colours."
    if "needs at least one arm" in err:
        return "Every class needs at least one arm (for example A, or Upper)."
    if "duplicate" in err:
        return "A class or arm name is repeated: " + err.split(":")[-1].strip() if ":" in err else "A class or arm name is repeated."
    if "grading" in err:
        return "The grading scale must go from the highest score down to 0."
    return err


def create_app(workspace) -> FastAPI:
    ws = Path(workspace).resolve()
    (ws / "assets").mkdir(parents=True, exist_ok=True)
    (ws / "output").mkdir(exist_ok=True)
    (ws / "pdf").mkdir(exist_ok=True)
    lock = threading.Lock()

    app = FastAPI(title="Magetech School Reports (local)", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    cfg_file = ws / "school.config.json"
    out_dir = ws / "output"
    master = out_dir / "Student_Register.xlsx"

    # ---------- helpers ----------
    def load_cfg():
        return json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else None

    def need_cfg():
        cfg = load_cfg()
        if cfg is None:
            raise HTTPException(409, "Please finish the school setup first.")
        return cfg

    def logo_file():
        for p in (ws / "assets").glob("logo.*"):
            return p
        return None

    def safe_path(rel: str) -> Path:
        p = (ws / rel).resolve()
        ok = p.is_file() and (out_dir.resolve() in p.parents or (ws / "pdf").resolve() in p.parents)
        if not ok or p.suffix.lower() not in (".xlsx", ".docx", ".pdf"):
            raise HTTPException(404, "File not found.")
        return p

    def files():
        res = []
        for p in sorted(out_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".xlsx", ".docx") and not p.name.startswith("~"):
                kind = "register" if p.name == "Student_Register.xlsx" else ("class_register" if p.name.endswith("_ClassRegister.docx") else "workbook")
                res.append({"path": str(p.relative_to(ws)), "name": p.name, "folder": p.parent.name if p.parent != out_dir else "",
                            "kind": kind, "size": p.stat().st_size})
        return res

    def read_pupils():
        return register.read_master(master) if master.exists() else []

    def read_upload(data: bytes, filename: str, limit=MAX_UPLOAD):
        if len(data) > limit:
            raise HTTPException(413, "That file is too big.")
        return data

    # ---------- state ----------
    @app.get("/api/state")
    def state():
        cfg = load_cfg()
        pupils = read_pupils()
        per_arm = {}
        unplaced = 0
        if cfg:
            known = {(c["name"].lower(), a.lower()) for c in cfg["classes"] for a in c["arms"]}
            for s in pupils:
                k = (s["class"].lower(), s["arm"].lower())
                if k in known:
                    per_arm[f"{s['class']}|{s['arm']}"] = per_arm.get(f"{s['class']}|{s['arm']}", 0) + 1
                else:
                    unplaced += 1
        arms = []
        if cfg:
            plan = scaffold.plan(cfg)
            pairs = [(c["name"], a) for c in cfg["classes"] for a in c["arms"]]
            for (folder, fname), (cname, arm) in zip(plan, pairs):
                wbp = out_dir / folder / fname
                doc = out_dir / folder / fname.replace(".xlsx", "_ClassRegister.docx")
                arms.append({"class": cname, "arm": arm, "pupils": per_arm.get(f"{cname}|{arm}", 0),
                             "workbook": str(wbp.relative_to(ws)) if wbp.exists() else None,
                             "class_register": str(doc.relative_to(ws)) if doc.exists() else None})
        return {"version": __version__, "workspace": str(ws), "configured": cfg is not None, "config": cfg, "arms": arms,
                "has_logo": logo_file() is not None, "pupils": len(pupils), "per_arm": per_arm, "unplaced": unplaced,
                "files": files(), "can_print_pdf": bool(shutil.which("soffice") or shutil.which("libreoffice")),
                "default_grading": DEFAULT_GRADING}

    # ---------- setup ----------
    @app.post("/api/logo")
    async def upload_logo(file: UploadFile = File(...)):
        data = read_upload(await file.read(), file.filename, MAX_LOGO)
        ext = Path(file.filename or "").suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg"):
            raise HTTPException(400, "Please upload a PNG or JPG picture.")
        from PIL import Image
        import io
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception:
            raise HTTPException(400, "That file is not a valid picture.")
        for old in (ws / "assets").glob("logo.*"):
            old.unlink()
        dest = ws / "assets" / f"logo{'.jpg' if ext == '.jpeg' else ext}"
        dest.write_bytes(data)
        return {"colors": colors.suggest(dest)}

    @app.get("/api/logo")
    def get_logo():
        p = logo_file()
        if not p:
            raise HTTPException(404, "No logo")
        return FileResponse(p)

    @app.post("/api/config")
    def save_config(body: dict):
        cfg = dict(body)
        cfg.setdefault("school", {})
        lf = logo_file()
        if lf:
            cfg["school"]["logo_path"] = f"assets/{lf.name}"
        cfg["school"]["phones"] = [p.strip() for p in cfg["school"].get("phones", []) if str(p).strip()]
        cfg.setdefault("arm_capacity", 40)
        cfg["arm_capacity"] = max(5, min(200, int(cfg["arm_capacity"])))
        cfg["grading"] = sorted(cfg.get("grading", []), key=lambda g: -int(g["min"]))
        for g in cfg["grading"]:
            g["min"] = int(g["min"])
        errs = config.validate(cfg)
        subs = cfg.get("subjects", {})
        for c in cfg.get("classes", []):
            names = [s.strip() for s in subs.get(c["name"], []) if s.strip()]
            subs[c["name"]] = names
            if not names:
                errs.append(f"Please add the subjects for {c['name']}.")
            if len({n.lower() for n in names}) != len(names):
                errs.append(f"A subject is repeated in {c['name']}.")
        cfg["subjects"] = subs
        if errs:
            return JSONResponse({"errors": [_friendly(e) for e in errs]}, status_code=422)
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return {"ok": True}

    # ---------- build / sync ----------
    def _rel(paths):
        return [str(Path(p).relative_to(ws)) for p in paths]

    def _sync_result(res):
        return {"synced": [{"path": str(Path(p).relative_to(ws)), "pupils": n} for p, n in res["synced"]],
                "unplaced": [{"id": s["id"], "name": s["name"], "class": s["class"], "arm": s["arm"]} for s in res["unassigned"]]}

    @app.post("/api/build")
    def build(body: BuildIn):
        cfg = need_cfg()
        with lock:
            try:
                created, skipped = pipeline.build_real(cfg, out_dir, ws, force=body.force)
                res = pipeline.sync_all(cfg, out_dir, ws)
            except (ValueError, FileNotFoundError) as e:
                raise HTTPException(400, str(e))
        return {"created": _rel(created), "kept": _rel(skipped), **_sync_result(res)}

    @app.post("/api/sync")
    def sync():
        cfg = need_cfg()
        with lock:
            try:
                res = pipeline.sync_all(cfg, out_dir, ws)
            except (ValueError, FileNotFoundError) as e:
                raise HTTPException(400, str(e))
        return {"missing": _rel(res["missing"]), **_sync_result(res)}

    # ---------- pupils ----------
    @app.get("/api/register/template")
    def template():
        cfg = need_cfg()
        tmp = Path(tempfile.mkdtemp()) / "Pupil_List_Template.xlsx"
        register.build_master(cfg, [], tmp)
        return FileResponse(tmp, filename="Pupil_List_Template.xlsx")

    async def _parse(file, default_class, default_arm):
        cfg = need_cfg()
        data = read_upload(await file.read(), file.filename)
        try:
            rows = importer.read(data, file.filename)
        except ValueError as e:
            raise HTTPException(400, str(e))
        good, problems = importer.check(rows, cfg, default_class, default_arm)
        return cfg, rows, good, problems

    @app.post("/api/register/preview")
    async def preview(file: UploadFile = File(...), default_class: str = Form(""), default_arm: str = Form("")):
        cfg, rows, good, problems = await _parse(file, default_class, default_arm)
        have = {s["id"] for s in read_pupils()}
        return {"total": len(rows), "ok": len(good), "will_update": sum(1 for g in good if g["id"] in have),
                "will_add": sum(1 for g in good if g["id"] not in have), "problems": problems[:200],
                "problem_count": len(problems), "sample": good[:8]}

    @app.post("/api/register/import")
    async def import_pupils(file: UploadFile = File(...), default_class: str = Form(""), default_arm: str = Form("")):
        cfg, rows, good, problems = await _parse(file, default_class, default_arm)
        if not good:
            raise HTTPException(400, "There are no valid pupils to add. Check the problems list.")
        with lock:
            if not master.exists():
                register.build_master(cfg, [], master)
            added, updated = register.merge_into_master(master, good)
            res = None
            try:
                res = _sync_result(pipeline.sync_all(cfg, out_dir, ws))
            except (ValueError, FileNotFoundError) as e:
                raise HTTPException(400, str(e))
        return {"added": added, "updated": updated, "skipped": len(problems), **res}

    @app.post("/api/pupils")
    def add_pupil(p: PupilIn):
        cfg = need_cfg()
        good, problems = importer.check([{"id": p.id.strip(), "name": p.name.strip(), "class": p.cls, "arm": p.arm}], cfg)
        if problems:
            raise HTTPException(400, f"Cannot add this pupil: {problems[0]['issue']}.")
        with lock:
            if not master.exists():
                register.build_master(cfg, [], master)
            added, updated = register.merge_into_master(master, good)
            res = _sync_result(pipeline.sync_all(cfg, out_dir, ws))
        return {"added": added, "updated": updated, **res}

    @app.get("/api/pupils")
    def list_pupils(q: str = "", limit: int = 100):
        q = q.strip().lower()
        rows = [s for s in read_pupils() if not q or q in s["name"].lower() or q in s["id"].lower()]
        return {"total": len(rows), "pupils": rows[:max(1, min(limit, 500))]}

    # ---------- files and printing ----------
    @app.get("/api/download")
    def download(path: str):
        p = safe_path(path)
        return FileResponse(p, filename=p.name)

    @app.post("/api/pdf")
    def make_pdf(body: PdfIn):
        if not (shutil.which("soffice") or shutil.which("libreoffice")):
            raise HTTPException(501, "To print as PDF, LibreOffice must be installed on this computer. You can still print straight from Excel.")
        wb = safe_path(body.workbook)
        if wb.suffix.lower() != ".xlsx" or wb.name == "Student_Register.xlsx":
            raise HTTPException(400, "Choose a class workbook.")
        try:
            pdf = export.print_pdf(wb, ws / "pdf", pupil_id=(body.pupil_id or None))
        except Exception:
            raise HTTPException(500, "Could not make the PDF. Please try again.")
        return {"path": str(pdf.relative_to(ws)), "name": pdf.name}

    # ---------- page ----------
    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    @app.exception_handler(Exception)
    async def boom(request, exc):  # never echo details: they could contain pupil data
        return JSONResponse({"error": "Something went wrong. Please try again."}, status_code=500)

    return app
