# Roadmap

**Phase 1 (done):** repo structure, skill and agent contracts, config schema and validation, term logic, folder scaffolding, tests.
**Phase 2 (done for demo):** register-skill (Excel register plus Word class register via class-register-doc) and broadsheet-skill implementations (openpyxl, formulas, validation, protection).
**Phase 3 (done for demo):** report-skill: report card layout from the reference image, print setup, student selector.
**Phase 4:** automation-skill: bulk PDF export, register sync.
**Phase 5:** test build with a real school's config.

## Note
The items below are collected from the user by `intake-skill` at build time, not by the repo authors.

## Inputs collected at intake
- Reference image of the report card design (needed for Phase 3).
- Final grading scale and subject lists per class.

## Resolved
- Word document = class register (names and ID numbers per class arm), regenerated from the Excel register.

## 1.0.2
Done: scoring style choice, empty-register build, sync, PDF printing for sheets or one pupil.
Next: one PDF per pupil for a whole class, beginner web interface (see WEB_APP_PLAN.md), MCP live-client test, Excel verification.

## 1.1.1
Done: robust logo pipeline (CMYK/WebP/BMP/TIFF photos normalised to PNG, 10 MB, client-side
shrink), logo resolution by file name so reports never lose the crest, in-memory pupil template,
friendly build/config errors with server-side logging, recovery button on Home when class files
are missing, automatic free-port choice for `magetech-report web`, faster empty-register build.
Next: one PDF per pupil for a whole class, MCP live-client test, check the web app by eye in
Chrome/Edge on a real school machine, verify the workbooks in Microsoft Excel.

## 1.2 (planned)
School-branded web workspace (theme colours and crest from `school.config.json`, approved dashboard
layout), branded Word class register (one document per class, a section per arm, Class column and
signature lines), Excel pupil-list
upload template, file names with session and term (renamed in place, scores kept), Download-all
ZIP and a "Date added" column. Design mockups: [DESIGN_PREVIEW.md](DESIGN_PREVIEW.md).
