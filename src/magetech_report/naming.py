"""File naming for a school workspace (v1.2) and migration of 1.1.x file names.

One place decides what every generated file is called, so the web app, the CLI, the ZIP
download and the migration all agree. Names carry the school (master/templates), the class
and arm, the session and the term, e.g.::

    output/Student Register - Bright Future Academy - 2026-2027.xlsx
    output/Grade 1/Grade 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx
    output/Grade 1/Grade 1 - Class Register - 2026-2027 Term 2.docx
"""
import logging
import re
from pathlib import Path

log = logging.getLogger("magetech_report.naming")

_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(value, fallback="Class", maxlen=60):
    """A file-name-safe label that keeps normal words and unicode, without illegal chars."""
    text = _ILLEGAL.sub(" ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip().strip(".").strip()
    if len(text) > maxlen:
        text = text[:maxlen].rstrip(" .")
    return text or fallback


def session_of(cfg):
    return str((cfg.get("academic") or {}).get("session", "")).strip()


def session_slug(cfg):
    return safe_name(session_of(cfg).replace("/", "-"), "Session", 32)


def term_number(cfg):
    try:
        return int((cfg.get("academic") or {}).get("term", 1))
    except (TypeError, ValueError):
        return 1


def term_label(cfg):
    return f"Term {term_number(cfg)}"


def tag(cfg):
    """Session + term, e.g. ``2026-2027 Term 2``."""
    return f"{session_slug(cfg)} {term_label(cfg)}"


def school_slug(cfg):
    return safe_name((cfg.get("school") or {}).get("name"), "School", 60)


# ---- names (file names only) ----
def master_name(cfg):
    return f"Student Register - {school_slug(cfg)} - {session_slug(cfg)}.xlsx"


def class_folder(cfg, class_name):
    return safe_name(class_name, "Class", 60)


def arm_label(class_name, arm):
    return f"{safe_name(class_name, 'Class', 40)} {safe_name(arm, 'Arm', 40)}".strip()


def workbook_name(cfg, class_name, arm):
    return f"{arm_label(class_name, arm)} - Report Card & Broadsheet - {tag(cfg)}.xlsx"


def class_register_name(cfg, class_name):
    return f"{safe_name(class_name, 'Class', 60)} - Class Register - {tag(cfg)}.docx"


def template_filename(cfg):
    return f"Pupil List Template - {school_slug(cfg)} - {session_slug(cfg)}.xlsx"


def pupil_list_filename(cfg):
    return f"Pupil List - {school_slug(cfg)} - {session_slug(cfg)}.xlsx"


def zip_filename(cfg):
    return f"{school_slug(cfg)} - {tag(cfg)} - Report Files.zip"


def pdf_report_name(cfg, class_name, arm, pupil_name=None, pupil_id=None):
    who = safe_name(pupil_name or pupil_id or "Pupil", "Pupil", 60)
    return f"{arm_label(class_name, arm)} - Report Card - {who} - {tag(cfg)}.pdf"


def pdf_broadsheet_name(cfg, class_name, arm):
    return f"{arm_label(class_name, arm)} - Broadsheet - {tag(cfg)}.pdf"


def pdf_both_name(cfg, class_name, arm):
    return f"{arm_label(class_name, arm)} - Report Card & Broadsheet - {tag(cfg)}.pdf"


# ---- workspace-relative paths ("output/...") for the web app ----
def master_rel(cfg):
    return f"output/{master_name(cfg)}"


def workbook_rel(cfg, class_name, arm):
    return f"output/{class_folder(cfg, class_name)}/{workbook_name(cfg, class_name, arm)}"


def class_register_rel(cfg, class_name):
    return f"output/{class_folder(cfg, class_name)}/{class_register_name(cfg, class_name)}"


# ---- paths inside an output directory (CLI / pipeline) ----
def master_path(cfg, out_dir):
    return Path(out_dir) / master_name(cfg)


def workbook_path(cfg, out_dir, class_name, arm):
    return Path(out_dir) / class_folder(cfg, class_name) / workbook_name(cfg, class_name, arm)


def class_register_path(cfg, out_dir, class_name):
    return Path(out_dir) / class_folder(cfg, class_name) / class_register_name(cfg, class_name)


def class_register_paths(cfg, out_dir):
    return [class_register_path(cfg, out_dir, c["name"]) for c in cfg.get("classes", [])]


def arm_for_workbook(cfg, rel):
    """Return (class_name, arm) for a workspace-relative workbook path, or None."""
    rel = str(rel or "").replace("\\", "/").lstrip("/")
    for c in cfg.get("classes", []):
        for arm in c.get("arms", []):
            if workbook_rel(cfg, c["name"], arm) == rel:
                return c["name"], arm
    return None


# ---- legacy (1.1.x) names and migration ----
def _legacy_pairs(cfg):
    """Yield ((legacy_folder, legacy_fname), (class_name, arm)) for every arm."""
    from . import scaffold

    pairs = [(c["name"], arm) for c in cfg.get("classes", []) for arm in c.get("arms", [])]
    try:
        plan = scaffold.plan(cfg)
    except Exception:
        plan = []
    return list(zip(plan, pairs))


def migrate(cfg, out_dir):
    """Rename 1.1.x files to the v1.2 names in place, if the new file does not exist yet.

    Scores typed in the old workbooks are kept because the file is renamed, not rebuilt.
    Old per-arm Word registers are left for :func:`cleanup_legacy_registers` (called after the
    new per-class register has been generated).
    """
    out = Path(out_dir)
    moved = {"master": False, "workbooks": 0}
    old_master = out / "Student_Register.xlsx"
    new_master = out / master_name(cfg)
    try:
        if old_master.exists() and not new_master.exists():
            new_master.parent.mkdir(parents=True, exist_ok=True)
            old_master.replace(new_master)
            moved["master"] = True
    except OSError:
        log.warning("Could not rename the old pupil register", exc_info=True)
    for (folder, fname), (cname, arm) in _legacy_pairs(cfg):
        old = out / folder / fname
        new = workbook_path(cfg, out, cname, arm)
        try:
            if old.exists() and not new.exists():
                new.parent.mkdir(parents=True, exist_ok=True)
                old.replace(new)
                moved["workbooks"] += 1
        except OSError:
            log.warning("Could not rename the old workbook %s", old, exc_info=True)
    return moved


def cleanup_legacy_registers(cfg, out_dir):
    """Remove old per-arm ``*_ClassRegister.docx`` files once the new per-class register exists."""
    out = Path(out_dir)
    removed = 0
    for (folder, fname), (cname, arm) in _legacy_pairs(cfg):
        old = out / folder / fname.replace(".xlsx", "_ClassRegister.docx")
        new = class_register_path(cfg, out, cname)
        try:
            if old.exists() and new.exists():
                old.unlink()
                removed += 1
        except OSError:
            log.warning("Could not remove the old per-arm register %s", old, exc_info=True)
    return removed
