# Changelog

## 1.1.0
- **Local web app** (`magetech-report web`, or double-click `start_windows.bat`): guided setup wizard, logo with suggested colours, scoring-style choice, pupil upload with preview and problem list, add one pupil, file downloads, PDF printing. One school, no login, localhost only.
- Web API (FastAPI) wrapping the existing engine; no report logic duplicated.
- Master register now holds 3000 pupils (was 200). Importing matches on Student ID, so no duplicates.
- Fix: a school without a logo crashed the Word class register.

## 1.0.2
- **Scoring style is now a school choice:** `one_ca` (CA 40 + Exam 60), `two_ca` (20 + 20 + 60) or `auto` (follow the term). Intake asks for it.
- **`build` command:** real-school build with an empty register allowed. Never overwrites existing workbooks.
- **`sync` command:** pupils added to `Student_Register.xlsx` later flow into every arm workbook and Word class register. Reports pupils whose class or arm is not in the setup. Blocks duplicate IDs.
- **`pdf` command:** work stays in Excel; PDF only for printing, for the report card and broadsheet, or one selected pupil.
- Report card header centered: logo on top, school details centered beneath.
- Fix: `demo` failed when the output folder did not exist.
- Fix: dependencies (`python-docx`, `pillow`) declared in `pyproject.toml`.
- Complete repository contents: `src/`, `skills/`, `docs/`, `examples/`, `demo/`, `tests/`, `mcp/` and `.github/`.
- 21 automated tests.

## 0.1.0
- Intake skill and CLI (`magetech-report intake`)
- Config validation, term logic (1st term: CA 40 + Exam 60; 2nd/3rd: CA 20 + CA 20 + Exam 60)
- Student register, per-arm workbook (Report, Broadsheet, Traits, Register, Settings), Word class register
- Centered, print-ready A4 report card
- Register sync into arm workbooks
- Optional MCP server (experimental)
- Demo with fictional pupils
