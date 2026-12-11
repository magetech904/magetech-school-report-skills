---
name: register-skill
description: Builds and maintains the master student register (name, ID, class, arm) that feeds every broadsheet and report.
---

# Register Skill

Builds and maintains the master student register (name, ID, class, arm) that feeds every broadsheet and report.

## Contract
See `manifest.json` for inputs and outputs. All school details come from `school.config.json`.

## Class register (Word)
The Word document is the **class register**: student names and ID numbers per class arm. It is generated from the Excel Student Register, so one update flows to the register, the broadsheets and the Word class register.

## Rules
- Use Excel formulas, not pasted values.
- No school-specific data in code.
- Validate inputs before writing any file; fail with a clear message.

## Agents
- `agents/register-builder/AGENT.md`
- `agents/register-sync/AGENT.md`
- `agents/class-register-doc/AGENT.md`
- `agents/register-validator/AGENT.md`
