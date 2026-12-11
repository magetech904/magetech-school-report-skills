# Instructions for AI agents working in this repo

1. Read `skills.json`, then the `SKILL.md` and `manifest.json` of the skill you need.
2. Never hardcode school data. Read it from `school.config.json` (schema in `docs/CONFIG.md`).
3. Excel output must use formulas, not computed values, and be recalculated and checked for zero errors before delivery.
4. Print layout is a requirement: A4, centered, fit to one page wide, print area set.
5. Do not mix phases: scaffold and contracts first, workbook generation second, school-specific test builds last.
6. Always start with `intake-skill`. Run `magetech-report intake [config]` and ask the user every question it lists (school name, logo, motto, colors, address, phones, term, classes, arms, grading scale, subjects, report reference image). Do not invent or assume answers, and do not start another skill until intake is complete.
