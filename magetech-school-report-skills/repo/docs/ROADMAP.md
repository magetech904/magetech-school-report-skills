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
