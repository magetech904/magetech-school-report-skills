"""Load and validate school.config.json."""
import json
import re
from pathlib import Path

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER = "REPLACE_WITH"


class ConfigError(ValueError):
    pass


def load(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validate(cfg: dict, allow_placeholders: bool = False) -> list:
    """Return a list of problems. Empty list means valid."""
    errs = []
    school = cfg.get("school", {})
    for k in ("name", "address"):
        if not str(school.get(k, "")).strip():
            errs.append(f"school.{k} is required")
    if not school.get("phones"):
        errs.append("school.phones needs at least one number")

    colors = cfg.get("colors", {})
    for k in ("primary", "secondary", "text"):
        if not HEX.match(str(colors.get(k, ""))):
            errs.append(f"colors.{k} must be a hex colour like #1F3A5F")

    acad = cfg.get("academic", {})
    if acad.get("term") not in (1, 2, 3):
        errs.append("academic.term must be 1, 2 or 3")
    if acad.get("assessment_style", "auto") not in ("auto", "one_ca", "two_ca"):
        errs.append("academic.assessment_style must be auto, one_ca or two_ca")
    if not str(acad.get("session", "")).strip():
        errs.append("academic.session is required")

    classes = cfg.get("classes", [])
    if not classes:
        errs.append("classes must list at least one class")
    seen = set()
    for i, c in enumerate(classes):
        name = str(c.get("name", "")).strip()
        arms = c.get("arms", [])
        if not name:
            errs.append(f"classes[{i}].name is required")
        if name.lower() in seen:
            errs.append(f"duplicate class name: {name}")
        seen.add(name.lower())
        if not arms:
            errs.append(f"classes[{i}] ({name}) needs at least one arm")
        if len(set(a.upper() for a in arms)) != len(arms):
            errs.append(f"classes[{i}] ({name}) has duplicate arms")

    grading = cfg.get("grading", [])
    mins = [g.get("min") for g in grading]
    if not grading:
        errs.append("grading scale is required")
    elif mins != sorted(mins, reverse=True) or mins[-1] != 0:
        errs.append("grading must be in descending 'min' order and end at 0")

    if not allow_placeholders and PLACEHOLDER in json.dumps(cfg):
        errs.append("config still contains REPLACE_WITH_ placeholders")
    return errs
