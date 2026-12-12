---
name: automation-skill
description: Creates the class folder tree, exports reports to PDF in bulk, and propagates register changes to broadsheets and reports.
---

# Automation Skill

Creates the class folder tree, exports reports to PDF in bulk, and propagates register changes to broadsheets and reports.

## Contract
See `manifest.json` for inputs and outputs. All school details come from `school.config.json`.

## Commands
- `magetech-report build <config> --out <dir>`: folders and workbooks; register may be empty; never overwrites.
- `magetech-report sync <config> --out <dir>`: master register into every arm workbook and Word class register.
- `magetech-report pdf <workbook> [--pupil ID]`: PDF for printing only (Report and Broadsheet sheets).

## Rules
- Use Excel formulas, not pasted values.
- No school-specific data in code.
- Validate inputs before writing any file; fail with a clear message.

## Agents
- `agents/bulk-pdf-exporter/AGENT.md`
- `agents/folder-scaffolder/AGENT.md`
- `agents/sync-orchestrator/AGENT.md`
