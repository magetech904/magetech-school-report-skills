import argparse
import sys

from pathlib import Path

from . import config, intake, pipeline, scaffold, terms


def main(argv=None):
    p = argparse.ArgumentParser(prog="magetech-report")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.add_argument("config"); v.add_argument("--allow-placeholders", action="store_true")
    s = sub.add_parser("scaffold"); s.add_argument("config"); s.add_argument("--out", default="output")
    i = sub.add_parser("intake"); i.add_argument("config", nargs="?")
    d = sub.add_parser("demo"); d.add_argument("config"); d.add_argument("--out", default="demo")
    t = sub.add_parser("term-info"); t.add_argument("term", type=int)
    a = p.parse_args(argv)

    if a.cmd == "term-info":
        for c in terms.components(a.term):
            print(f"{c.label}: {c.max_marks}")
        print(f"Total: {terms.total_max(a.term)}")
        return 0

    if a.cmd == "intake":
        cfg = config.load(a.config) if a.config else {}
        gaps = intake.missing(cfg)
        if not gaps:
            print("Intake complete"); return 0
        print("Ask the user:")
        for g in gaps: print(f" - [{g['field']}] {g['question']}")
        return 2

    if a.cmd == "demo":
        cfg = config.load(a.config)
        errs = config.validate(cfg)
        if errs:
            print("Config problems:"); [print(" -", e) for e in errs]
            return 1
        for p_ in pipeline.build_all(cfg, a.out, with_demo_scores=True, base=Path(a.config).resolve().parent):
            print(p_)
        return 0

    cfg = config.load(a.config)
    errs = config.validate(cfg, allow_placeholders=(a.cmd == "scaffold") or getattr(a, "allow_placeholders", False))
    if errs:
        print("Config problems:"); [print(" -", e) for e in errs]
        return 1
    if a.cmd == "validate":
        print("Config OK"); return 0
    for path in scaffold.create_folders(cfg, a.out):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
