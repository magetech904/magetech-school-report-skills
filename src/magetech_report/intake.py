"""Intake: find what is still missing so the agent can ask the user. Never guess values."""
import json

PLACEHOLDER = "REPLACE_WITH"

# (config path, question to ask the user)
QUESTIONS = [
    ("school.name", "What is the school name?"),
    ("school.logo_path", "Please upload the school logo."),
    ("school.motto", "What is the school motto?"),
    ("colors", "What are the school colors (primary and secondary)?"),
    ("school.address", "What is the school address?"),
    ("school.phones", "What are the school phone numbers or hotlines?"),
    ("academic.session", "Which academic session is it (e.g. 2026/2027)?"),
    ("academic.term", "Which term is it: 1st, 2nd or 3rd? (1st term: CA 40 + Exam 60; 2nd/3rd: CA 20 + CA 20 + Exam 60)"),
    ("academic.assessment_style", "How does your school score each subject? Option 1: ONE CA (over 40) + Exam (60) = 100. Option 2: TWO CAs (20 + 20) + Exam (60) = 100. Option 3: follow the term (1st term one CA, 2nd and 3rd term two CAs)."),
    ("classes", "Which classes does the school have (e.g. Prep 1, Grade 1)?"),
    ("arms", "How many arms does each class have (e.g. Prep 1A, Prep 1B)?"),
    ("grading", "What is the grading scale (grade, minimum score, remark)?"),
    ("subjects", "What are the subjects for each class?"),
    ("report_reference_image", "Please share the reference image of the report card design."),
]


def _get(cfg, dotted):
    cur = cfg
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _empty(v):
    return v in (None, "", [], {}) or PLACEHOLDER in json.dumps(v)


def missing(cfg: dict) -> list:
    """Return the questions still unanswered, in the order they should be asked."""
    out = []
    for key, q in QUESTIONS:
        if key == "colors":
            c = cfg.get("colors", {})
            gap = _empty(c.get("primary")) or _empty(c.get("secondary"))
        elif key == "arms":
            cl = cfg.get("classes") or []
            gap = not cl or any(_empty(c.get("arms")) for c in cl)
        elif key == "subjects":
            subj, cl = cfg.get("subjects") or {}, cfg.get("classes") or []
            gap = not cl or any(_empty(subj.get(c.get("name"))) for c in cl)
        else:
            gap = _empty(_get(cfg, key) if "." in key else cfg.get(key))
        if gap:
            out.append({"field": key, "question": q})
    return out
