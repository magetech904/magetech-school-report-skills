# Changelog

## 1.1.1
- **Fix: the report files are generated even when the logo is a print-ready CMYK JPEG.** Every
  uploaded logo is now re-encoded to a clean RGB PNG (rotated correctly, resized, transparent
  background flattened onto white), so a photo or print file can never block the build again.
- **Fix: logo upload is easy.** Accepts PNG, JPG, WebP, BMP, GIF and TIFF up to 10 MB (was 3 MB);
  the page shrinks big phone photos before uploading, shows a preview, supports drag and drop,
  and confirms with a message. Colours are still suggested from the logo.
- **Fix: the logo always appears on the report card and Word class register**, even when
  `assets/` holds `logo.png` while `school.config.json` still names `logo.jpg`. The files are
  resolved automatically and an unreadable picture can no longer stop file generation.
- **Fix: a failed build is no longer a dead end.** Home shows **Create the class files** when the
  setup exists but class workbooks are missing, the wizard explains what went wrong in plain
  words, and a successful build lands on **My files** so the files are visible straight away.
- **Fix: the pupil list template downloads again** on locked-down Windows accounts (built in
  memory, no temp folder) and no longer leaves temp folders behind.
- **Fix: plain errors instead of raw system messages** for bad class names, arm capacity and
  grading values. The server logs technical details for support and never shows them to the school.
- **Fix: `magetech-report web` picks the next free port** when 8765 is already in use and opens
  the right address.
- Faster first build on an empty register: the class files are no longer synced twice.
- Tests: web tests no longer need `httpx`; new regression tests cover CMYK logos, WebP/BMP
  uploads, the 10 MB limit, stale logo paths, template bytes, friendly build errors and config
  validation.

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
