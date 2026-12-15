"""End-to-end build: master register, arm workbooks and Word class registers (one per class)."""
from pathlib import Path

from . import broadsheet, classdoc, config, demo, logo as logo_mod, naming, register, scaffold, terms

_ = scaffold  # legacy names for migration live in naming; keep the import for clarity


def _refresh_logo(cfg, base):
    """Point the config at the logo file that is really on disk (assets/logo.*)."""
    try:
        logo_mod.refresh(cfg, base)
    except Exception:  # a bad logo path must never block a build
        pass


def _classes(cfg):
    return [(c["name"], list(c["arms"])) for c in cfg["classes"]]


def class_register_paths(cfg, out_dir):
    """The class register paths for the current term (whether or not they exist yet)."""
    return naming.class_register_paths(cfg, out_dir)


def _write_class_registers(cfg, out_dir, students, base):
    """One Word document per class, a section per arm."""
    made = []
    for cname, arms in _classes(cfg):
        arm_students = [(arm, register.for_arm(students, cname, arm)) for arm in arms]
        path = naming.class_register_path(cfg, out_dir, cname)
        classdoc.build_class_register(cfg, cname, arm_students, path, base)
        made.append(path)
    return made


def build_all(cfg, out_dir, students=None, with_demo_scores=False, base="."):
    """students: list from the master register. If None, fictional demo pupils are generated."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = dict(cfg); cfg["_base"] = str(base)
    _refresh_logo(cfg, base)
    if students is None:
        d = cfg.get("demo", {})
        students = []
        for c in cfg["classes"]:
            for a in c["arms"]:
                students += demo.make_students(c["name"], a, d.get("students_per_arm", 15), d.get("seed", 1))
    master = out / naming.master_name(cfg)
    register.build_master(cfg, students, master)
    dup = register.duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs: {dup}")
    made = []
    for cname, arms in _classes(cfg):
        subjects = cfg["subjects"][cname]
        for a in arms:
            arm_students = register.for_arm(students, cname, a)
            scores = traits = None
            if with_demo_scores:
                scores, traits = demo.make_scores(cfg, subjects, terms.for_config(cfg), len(arm_students), cfg.get("demo", {}).get("seed", 1))
            wb_path = naming.workbook_path(cfg, out, cname, a)
            broadsheet.build_arm_workbook(cfg, cname, a, arm_students, subjects, wb_path, scores, traits)
            made.append(wb_path)
    _write_class_registers(cfg, out, students, base)
    return made


def build_real(cfg, out_dir, base=".", force=False):
    """Real-school build. The register may be empty: pupils can be added later and picked up by `sync`.

    Old (1.1.x) files are renamed to the new names first, so typed scores are kept. Never overwrites
    an arm workbook that already exists unless force=True. Returns (created, skipped)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = dict(cfg); cfg["_base"] = str(base)
    _refresh_logo(cfg, base)
    naming.migrate(cfg, out)
    master = out / naming.master_name(cfg)
    if not master.exists():
        register.build_master(cfg, [], master)
    students = register.read_master(master)
    dup = register.duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs: {dup}")
    created, skipped = [], []
    for cname, arms in _classes(cfg):
        for arm in arms:
            target = naming.workbook_path(cfg, out, cname, arm)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and not force:
                skipped.append(target)
                continue
            arm_students = register.for_arm(students, cname, arm)
            broadsheet.build_arm_workbook(cfg, cname, arm, arm_students, cfg["subjects"][cname], target)
            created.append(target)
    _write_class_registers(cfg, out, students, base)
    naming.cleanup_legacy_registers(cfg, out)
    return created, skipped


def sync_all(cfg, out_dir, base="."):
    """Pull the master register into every arm workbook and refresh the class registers.

    Returns {"synced": [(path, n)], "missing": [paths not built yet],
    "registers": [class register paths], "unassigned": [pupils whose class/arm is not in the config]}."""
    out = Path(out_dir)
    _refresh_logo(cfg, base)
    naming.migrate(cfg, out)
    master = out / naming.master_name(cfg)
    if not master.exists():
        raise FileNotFoundError(f"{master} not found. Run `build` first.")
    students = register.read_master(master)
    dup = register.duplicates(students)
    if dup:
        raise ValueError(f"Duplicate student IDs: {dup}")
    cap = int(cfg.get("arm_capacity", 40))
    res = {"synced": [], "missing": [], "unassigned": [], "registers": []}
    known = set()
    for cname, arms in _classes(cfg):
        for arm in arms:
            known.add((cname.lower(), arm.lower()))
            target = naming.workbook_path(cfg, out, cname, arm)
            if not target.exists():
                res["missing"].append(target)
                continue
            n = register.sync_arm_workbook(master, target, cname, arm, cap, students=students)
            res["synced"].append((target, n))
    res["registers"] = _write_class_registers(cfg, out, students, base)
    naming.cleanup_legacy_registers(cfg, out)
    res["unassigned"] = [s for s in students if (s["class"].lower(), s["arm"].lower()) not in known]
    return res
