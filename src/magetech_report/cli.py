import argparse
import sys

from pathlib import Path

from . import config, export, intake, naming, pipeline, scaffold, terms


def _nice_pdf_name(workbook, sheets, pupil):
    """Turn '<Class> <Arm> - Report Card & Broadsheet - <tag>.xlsx' into a clear PDF name."""
    stem = Path(workbook).stem
    marker = " - Report Card & Broadsheet - "
    if marker not in stem:
        return None
    arm, tag = stem.split(marker, 1)
    if len(sheets) == 1:
        key = sheets[0].lower()
        kind = {"report": "Report Card", "broadsheet": "Broadsheet"}.get(key, sheets[0])
    else:
        kind = "Report Card & Broadsheet"
    if pupil and kind == "Report Card":
        kind = f"Report Card - {pupil}"
    return f"{arm} - {kind} - {tag}.pdf"


def free_port(start, count=20):
    """Return the first port in ``start .. start+count-1`` that can be bound, or None."""
    import socket

    for port in range(start, start + count):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    return None


def main(argv=None):
    p = argparse.ArgumentParser(prog="magetech-report")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.add_argument("config"); v.add_argument("--allow-placeholders", action="store_true")
    s = sub.add_parser("scaffold"); s.add_argument("config"); s.add_argument("--out", default="output")
    i = sub.add_parser("intake"); i.add_argument("config", nargs="?")
    d = sub.add_parser("demo"); d.add_argument("config"); d.add_argument("--out", default="demo")
    b = sub.add_parser("build"); b.add_argument("config"); b.add_argument("--out", default="output"); b.add_argument("--force", action="store_true")
    y = sub.add_parser("sync"); y.add_argument("config"); y.add_argument("--out", default="output")
    f = sub.add_parser("pdf"); f.add_argument("workbook"); f.add_argument("--out", default="pdf"); f.add_argument("--pupil"); f.add_argument("--sheets")
    w = sub.add_parser("web", help="open the local web interface")
    w.add_argument("--workspace", default="magetech_workspace"); w.add_argument("--port", type=int, default=8765); w.add_argument("--no-browser", action="store_true")
    w.add_argument("--strict-port", action="store_true", help="fail if --port is busy instead of picking the next free one")
    pw = sub.add_parser("password", help="set or change the shared access password for the web app")
    pw.add_argument("--workspace", default="magetech_workspace"); pw.add_argument("--password")
    t = sub.add_parser("term-info"); t.add_argument("term", type=int); t.add_argument("--style", default="auto")
    a = p.parse_args(argv)

    if a.cmd == "term-info":
        for c in terms.components(a.term, a.style):
            print(f"{c.label}: {c.max_marks}")
        print(f"Total: {terms.total_max(a.term, a.style)}")
        return 0

    if a.cmd == "intake":
        cfg = config.load(a.config) if a.config else {}
        gaps = intake.missing(cfg)
        if not gaps:
            print("Intake complete"); return 0
        print("Ask the user:")
        for g in gaps: print(f" - [{g['field']}] {g['question']}")
        return 2

    if a.cmd == "password":
        from .web.auth import AuthStore

        store = AuthStore(Path(a.workspace).resolve() / ".web-auth.json")
        password = a.password
        if not password:
            import getpass
            try:
                password = getpass.getpass("New access password: ")
                again = getpass.getpass("Repeat the password: ")
            except (KeyboardInterrupt, EOFError):
                print("\nCancelled.")
                return 1
            if password != again:
                print("The two passwords do not match.")
                return 1
        try:
            store.set_password(password)
        except ValueError as exc:
            print(exc)
            return 1
        print("Access password saved for", Path(a.workspace).resolve())
        return 0

    if a.cmd == "web":
        try:
            import uvicorn
            from .web.app import create_app
        except ImportError:
            print('The web interface needs extra packages. Run:  pip install "magetech-report[web]"')
            return 1
        import logging, threading, webbrowser
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
        port = free_port(a.port)
        if port is None:
            print(f"Ports {a.port} to {a.port + 19} are all busy. Close another copy of this app, then try again.")
            return 1
        if a.strict_port and port != a.port:
            print(f"Port {a.port} is already in use. Close the other copy of this app, then try again.")
            return 1
        url = f"http://127.0.0.1:{port}"
        print(f"Magetech School Reports is starting.\nOpen {url} in your browser (it should open by itself).\nYour files are kept in: {Path(a.workspace).resolve()}\nPress Ctrl+C to stop.")
        print("First time or forgot it? Set the access password at the first screen, or run: magetech-report password")
        if not a.no_browser:
            threading.Timer(1.2, lambda: webbrowser.open(url)).start()
        uvicorn.run(create_app(a.workspace), host="127.0.0.1", port=port, log_level="warning")
        return 0

    if a.cmd == "pdf":
        if a.sheets:
            sheets = tuple(x.strip() for x in a.sheets.split(","))
        else:
            sheets = ("Report",) if a.pupil else ("Report", "Broadsheet")
        print(export.print_pdf(a.workbook, a.out, sheets, a.pupil,
                               out_name=_nice_pdf_name(a.workbook, sheets, a.pupil)))
        return 0

    if a.cmd in ("build", "sync"):
        cfg = config.load(a.config)
        errs = config.validate(cfg)
        if errs:
            print("Config problems:"); [print(" -", e) for e in errs]
            return 1
        base = Path(a.config).resolve().parent
        if a.cmd == "build":
            created, skipped = pipeline.build_real(cfg, a.out, base, a.force)
            for p_ in created: print("created ", p_)
            for p_ in skipped: print("kept    ", p_, "(already exists; use `sync` to update pupils, or --force to rebuild)")
            if not created and not skipped:
                print("No class arms in the school setup.")
            print("Add pupils to", Path(a.out) / naming.master_name(cfg),
                  "any time, then run: magetech-report sync", a.config, "--out", a.out)
            return 0
        res = pipeline.sync_all(cfg, a.out, base)
        for p_, n in res["synced"]: print(f"synced {n:>3} pupils  {p_}")
        for p_ in res["missing"]: print("not built yet:", p_)
        for s_ in res["unassigned"]: print(f"NOT PLACED: {s_['id']} {s_['name']} (class '{s_['class']}', arm '{s_['arm']}' is not in the school setup)")
        return 0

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
