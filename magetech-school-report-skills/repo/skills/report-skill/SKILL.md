---
name: report-skill
description: Designs the print-ready A4 report card as the first sheet, pulling every value from the broadsheet by student selector, with grades, remarks and positions.
---

# Report Skill

Designs the print-ready A4 report card as the first sheet, pulling every value from the broadsheet by student selector, with grades, remarks and positions.

## Contract
See `manifest.json` for inputs and outputs. All school details come from `school.config.json`.

## Layout rules (header)
1. The school logo sits at the very top, centered horizontally on the printable width.
2. Directly beneath it, each on its own centered line spanning the full width: school name, motto, address, phone numbers.
3. A thin accent band, then the title bar (report title, term, session).
4. The pupil information panel comes after the title bar. Everything is centered on the page (`horizontalCentered`), A4 portrait, one page.
5. Never place the logo beside the text, and never left-align the header block.
6. Header text comes from the Settings sheet, never typed into the report.

## Rules
- Use Excel formulas, not pasted values.
- No school-specific data in code.
- Validate inputs before writing any file; fail with a clear message.

## Agents
- `agents/print-checker/AGENT.md`
- `agents/remark-writer/AGENT.md`
- `agents/report-designer/AGENT.md`
