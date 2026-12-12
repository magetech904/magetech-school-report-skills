---
name: broadsheet-skill
description: Generates one broadsheet workbook per class arm: students across columns, subjects down rows, four rows per subject (CA1, CA2, Exam, Total) with term-aware logic, totals, averages and positions.
---

# Broadsheet Skill

Generates one broadsheet workbook per class arm: students across columns, subjects down rows, four rows per subject (CA1, CA2, Exam, Total) with term-aware logic, totals, averages and positions.

## Contract
See `manifest.json` for inputs and outputs. All school details come from `school.config.json`.

## Scoring style
The component rows come from `academic.assessment_style`: `one_ca` (CA 40, Exam 60), `two_ca` (CA 20, CA 20, Exam 60) or `auto` (term rule). Never hardcode the structure; read `terms.for_config(cfg)`.

## Rules
- Use Excel formulas, not pasted values.
- No school-specific data in code.
- Validate inputs before writing any file; fail with a clear message.

## Agents
- `agents/broadsheet-generator/AGENT.md`
- `agents/ranking-calculator/AGENT.md`
- `agents/score-validator/AGENT.md`
