---
name: broadsheet-skill
description: Generates one broadsheet workbook per class arm: students across columns, subjects down rows, four rows per subject (CA1, CA2, Exam, Total) with term-aware logic, totals, averages and positions.
---

# Broadsheet Skill

Generates one broadsheet workbook per class arm: students across columns, subjects down rows, four rows per subject (CA1, CA2, Exam, Total) with term-aware logic, totals, averages and positions.

## Contract
See `manifest.json` for inputs and outputs. All school details come from `school.config.json`.

## Rules
- Use Excel formulas, not pasted values.
- No school-specific data in code.
- Validate inputs before writing any file; fail with a clear message.

## Agents
- `agents/broadsheet-generator/AGENT.md`
- `agents/ranking-calculator/AGENT.md`
- `agents/score-validator/AGENT.md`
