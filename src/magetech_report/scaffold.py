"""folder-scaffolder agent: class folders and arm workbook path plan."""
import re
from pathlib import Path


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9 _-]", "", name).strip()


def plan(cfg: dict) -> list:
    """Return [(class_folder, arm_workbook_filename)] for every class arm."""
    out = []
    seen = set()
    for c in cfg["classes"]:
        folder = safe(c["name"])
        for arm in c["arms"]:
            a = safe(arm).replace(" ", "")
            a = a.upper() if len(a) == 1 else a
            fname = f"{folder.replace(' ', '')}{a}.xlsx"
            key = (folder.lower(), fname.lower())
            if key in seen:
                raise ValueError(f"duplicate target: {folder}/{fname}")
            seen.add(key)
            out.append((folder, fname))
    return out


def create_folders(cfg: dict, out_dir) -> list:
    """Create class folders. Returns the planned workbook paths (files are made by broadsheet-skill)."""
    out_dir = Path(out_dir)
    paths = []
    for folder, fname in plan(cfg):
        (out_dir / folder).mkdir(parents=True, exist_ok=True)
        paths.append(out_dir / folder / fname)
    return paths
