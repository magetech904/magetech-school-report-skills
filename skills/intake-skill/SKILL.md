---
name: intake-skill
description: Runs first, before any other skill. Interviews the user for every school detail the build needs and writes school.config.json. Nothing is assumed or invented.
---

# Intake Skill

Every other skill requires a complete `school.config.json`. This skill collects it.

## When to run
At the start of every new build, and whenever `magetech-report intake <config>` reports gaps.

## Procedure
1. Run `magetech-report intake [school.config.json]`. It prints the questions still unanswered.
2. Ask the user those questions in order, in plain language. Group related ones (e.g. name, motto, logo together).
3. Write the answers into `school.config.json`. Re-run intake until it says "Intake complete".
4. Run `magetech-report validate school.config.json`. Fix any problems with the user.
5. Only then hand over to register-skill.

## Questions covered
School name, logo, motto, colors, address, phones, session, term, classes, arms per class, grading scale, subjects per class, report card reference image.

## Rules
- Never fill a placeholder yourself. Ask.
- Do not start a build with an incomplete config.
- Keep to the user's own wording for class names (Prep 1, PE1, Grade 1).
