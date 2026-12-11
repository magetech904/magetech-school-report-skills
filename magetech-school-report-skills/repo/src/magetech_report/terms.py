"""Term assessment rules. Single source of truth for score components."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Component:
    key: str
    label: str
    max_marks: int


_TERMS = {
    1: (Component("ca", "CA", 40), Component("exam", "Exam", 60)),
    2: (Component("ca1", "1st CA", 20), Component("ca2", "2nd CA", 20), Component("exam", "Exam", 60)),
    3: (Component("ca1", "1st CA", 20), Component("ca2", "2nd CA", 20), Component("exam", "Exam", 60)),
}


def components(term: int) -> tuple:
    if term not in _TERMS:
        raise ValueError(f"term must be 1, 2 or 3, got {term!r}")
    return _TERMS[term]


def rows_per_subject(term: int) -> int:
    """Component rows plus the Total row."""
    return len(components(term)) + 1


def total_max(term: int) -> int:
    return sum(c.max_marks for c in components(term))
