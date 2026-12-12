"""Fictional demo data. No real pupils: names are generated and checked against nothing real."""
import random

FIRST = ["Amina", "Zainab", "Hafsat", "Maryam", "Khadija", "Halima", "Safiya", "Rukayya", "Nana", "Laila",
         "Musa", "Ibrahim", "Umar", "Yusuf", "Sadiq", "Bashir", "Idris", "Yahaya", "Nasir", "Ismail"]
LAST = ["Garba", "Lawal", "Danjuma", "Tanko", "Kabir", "Sulaiman", "Haruna", "Abba", "Dauda", "Mohammed",
        "Gambo", "Waziri", "Jibrin", "Shehu", "Magaji", "Audu", "Balarabe", "Kura", "Dankoli", "Sambo"]
TEACHER_REMARKS = {
    70: ["An excellent result. Keep up the good work.", "Outstanding performance this term."],
    60: ["A very good result. Aim even higher next term.", "Very good effort, keep it up."],
    50: ["A good result. More practice will bring improvement.", "Good work. Keep working hard."],
    40: ["A fair result. Put in more effort next term.", "Fair performance. Needs more attention at home."],
    0: ["Needs close support and regular practice.", "Must work harder next term."],
}
HEAD_REMARKS = ["Well done.", "Commendable. Keep it up.", "Encouraging progress.", "More effort is expected.", "A promising pupil."]


def make_students(class_name, arm, n, seed, banned=()):
    rnd = random.Random(seed)
    seen, out = set(banned), []
    while len(out) < n:
        name = f"{rnd.choice(LAST)} {rnd.choice(FIRST)}".upper()
        if name in seen:
            continue
        seen.add(name)
        out.append({"name": name, "id": f"DEMO-{100 + len(out) + 1}", "class": class_name, "arm": arm})
    return out


def make_scores(cfg, subjects, comps, n, seed):
    rnd = random.Random(seed + 1)
    scores, traits = {}, {}
    psy = cfg.get("psychomotor_skills") or ["Handwriting", "Games / Sport", "Handling Tools", "Drawing / Painting", "Rhyme"]
    eff = cfg.get("effective_areas") or ["Punctuality", "Neatness", "Co-operation", "Health", "Speaking", "Politeness", "Attitude to Work"]
    for i in range(n):
        ability = 0.9 if i == 0 else rnd.uniform(0.42, 0.97)
        per, tot = {}, 0
        for s in subjects:
            vals = []
            for c in comps:
                f = min(1.0, max(0.05, ability + rnd.uniform(-0.18, 0.12)))
                vals.append(round(c.max_marks * f))
            per[s] = vals
            tot += sum(vals)
        scores[i] = per
        pct = tot / (len(subjects) * 100) * 100
        band = max(k for k in TEACHER_REMARKS if pct >= k)
        base = 2 + round(ability * 3)
        ratings = {t: max(1, min(5, base + rnd.choice((-1, 0, 0, 1)))) for t in psy + eff}
        traits[i] = {"ratings": ratings, "teacher": rnd.choice(TEACHER_REMARKS[band]), "head": rnd.choice(HEAD_REMARKS)}
    return scores, traits
