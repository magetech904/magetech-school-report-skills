"""Assessment structure. Single source of truth for score components.

assessment_style (config.academic.assessment_style):
  "one_ca"  one CA over 40 + Exam 60            (any term)
  "two_ca"  CA1 20 + CA2 20 + Exam 60           (any term)
  "auto"    follow the term rule: 1st term one CA, 2nd/3rd term two CAs
"""
from dataclasses import dataclass

STYLES = ("auto", "one_ca", "two_ca")


@dataclass(frozen=True)
class Component:
    key: str
    label: str
    max_marks: int


_ONE = (Component("ca", "CA", 40), Component("exam", "Exam", 60))
_TWO = (Component("ca1", "1st CA", 20), Component("ca2", "2nd CA", 20), Component("exam", "Exam", 60))


def components(term: int, style: str = "auto") -> tuple:
    if term not in (1, 2, 3):
        raise ValueError(f"term must be 1, 2 or 3, got {term!r}")
    if style not in STYLES:
        raise ValueError(f"assessment_style must be one of {STYLES}, got {style!r}")
    if style == "one_ca":
        return _ONE
    if style == "two_ca":
        return _TWO
    return _ONE if term == 1 else _TWO


def for_config(cfg: dict) -> tuple:
    a = cfg["academic"]
    return components(a["term"], a.get("assessment_style", "auto"))


def rows_per_subject(term: int, style: str = "auto") -> int:
    """Component rows plus the Total row."""
    return len(components(term, style)) + 1


def total_max(term: int, style: str = "auto") -> int:
    return sum(c.max_marks for c in components(term, style))
