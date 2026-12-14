"""End-to-end build used by the CLI: master register, arm workbooks, Word class registers."""
from pathlib import Path

from . import broadsheet, classdoc, config, demo, logo as logo_mod, register, scaffold, terms


def _refresh_logo(cfg, base):
    """Point the config at the logo file that is really on disk (assets/logo.*)."""
    try:
        logo_mod.refresh(cfg, base)
    except Exception:  # a bad logo path must never block a build
        pass


def build_all(cfg, out_dir, students=None, with_demo_scores=False, base="."):
    """students: list from the master register. If None and demo data is requested, fictional pupils are generated."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = dict(cfg); cfg["_base"] = str(base)
    _refresh_logo(cfg, base)
    cls0 = cfg["classes"][0]
    if students is None:
        d = cfg.get("demo", {})
        students = []
        for c in cfg["classes"]:
            for a in c["arms"]:
                students += demo.make_students(c["name"], a, d.get("students_per_arm", 15), d.get("seed", 1))
    register.build_master(cfg, students, out / "Student_Register.xlsx")
    if register.duplicates(students):
        raise ValueError(f"Duplicate student IDs: {register.duplicates(students)}")
    made = []
    for (folder, fname), (c, a) in zip(scaffold.plan(cfg), [(c, a) for c in cfg["classes"] for a in c["arms"]]):
        cname = c["name"]
        arm_students = register.for_arm(students, cname, a)
        subjects = cfg["subjects"][cname]
        scores = traits = None
        if with_demo_scores:
            scores, traits = demo.make_scores(cfg, subjects, terms.for_config(cfg), len(arm_students), cfg.get("demo", {}).get("seed", 1))
        wb_path = out / folder / fname
        broadsheet.build_arm_workbook(cfg, cname, a, arm_students, subjects, wb_path, scores, traits)
        classdoc.build_class_register(cfg, cname, a, arm_students, out / folder / fname.replace(".xlsx", "_ClassRegister.docx"), base)
        made.append(wb_path)
    return made


def _arms(cfg):
    return [(c["name"], a) for c in cfg["classes"] for a in c["arms"]]


def build_real(cfg, out_dir, base=".", force=False):
    """Real-school build. The register may be empty: pupils can be added later and picked up by `sync`.

    Never overwrites an arm workbook that already exists (it may hold typed scores) unless force=True.
    Returns (created, skipped)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = dict(cfg); cfg["_base"] = str(base)
    _refresh_logo(cfg, base)
    master = out / "Student_Register.xlsx"
    if not master.exists():
        register.build_master(cfg, [], master)
    students = register.read_master(master)
    dup = register.duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs in the register: {dup}")
    created, skipped = [], []
    for (folder, fname), (cname, arm) in zip(scaffold.plan(cfg), _arms(cfg)):
        target = out / folder / fname
        if target.exists() and not force:
            skipped.append(target)
            continue
        arm_students = register.for_arm(students, cname, arm)
        broadsheet.build_arm_workbook(cfg, cname, arm, arm_students, cfg["subjects"][cname], target)
        classdoc.build_class_register(cfg, cname, arm, arm_students, out / folder / fname.replace(".xlsx", "_ClassRegister.docx"), base)
        created.append(target)
    return created, skipped


def sync_all(cfg, out_dir, base="."):
    """Pull the master register into every arm workbook and refresh the Word class registers.

    Returns {"synced": [(path, n)], "missing": [paths not built yet], "unassigned": [pupils whose class/arm is not in the config]}."""
    out = Path(out_dir)
    _refresh_logo(cfg, base)
    master = out / "Student_Register.xlsx"
    if not master.exists():
        raise FileNotFoundError(f"{master} not found. Run `build` first.")
    students = register.read_master(master)
    dup = register.duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs in the register: {dup}")
    cap = int(cfg.get("arm_capacity", 40))
    res = {"synced": [], "missing": [], "unassigned": []}
    known = set()
    for (folder, fname), (cname, arm) in zip(scaffold.plan(cfg), _arms(cfg)):
        known.add((cname.lower(), arm.lower()))
        target = out / folder / fname
        if not target.exists():
            res["missing"].append(target)
            continue
        n = register.sync_arm_workbook(master, target, cname, arm, cap)
        classdoc.build_class_register(cfg, cname, arm, register.for_arm(students, cname, arm),
                                      out / folder / fname.replace(".xlsx", "_ClassRegister.docx"), base)
        res["synced"].append((target, n))
    res["unassigned"] = [s for s in students if (s["class"].lower(), s["arm"].lower()) not in known]
    return res
