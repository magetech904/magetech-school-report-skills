"""End-to-end build used by the CLI: master register, arm workbooks, Word class registers."""
from pathlib import Path

from . import broadsheet, classdoc, config, demo, register, scaffold, terms


def build_all(cfg, out_dir, students=None, with_demo_scores=False, base="."):
    """students: list from the master register. If None and demo data is requested, fictional pupils are generated."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = dict(cfg); cfg["_base"] = str(base)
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
            scores, traits = demo.make_scores(cfg, subjects, terms.components(cfg["academic"]["term"]), len(arm_students), cfg.get("demo", {}).get("seed", 1))
        wb_path = out / folder / fname
        broadsheet.build_arm_workbook(cfg, cname, a, arm_students, subjects, wb_path, scores, traits)
        classdoc.build_class_register(cfg, cname, a, arm_students, out / folder / fname.replace(".xlsx", "_ClassRegister.docx"), base)
        made.append(wb_path)
    return made
