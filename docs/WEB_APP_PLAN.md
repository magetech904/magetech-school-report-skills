# Web application plan

The engine in this repo (CLI + Python package) stays the single source of report logic. A web app wraps it; it never re-implements formulas or layouts.

## Status
Step 1 and 2 below exist as the **local app** (`docs/LOCAL_APP.md`): API plus guided wizard for one school, no login. Accounts, hosting and multi-school isolation (steps 3 to 5) are still to do.

## Phases
1. **Engine API (FastAPI).** Endpoints wrapping `intake`, `build`, `sync`, `pdf`. Jobs run in a worker, not in a short-lived serverless function. Prove it on the fictional demo data first.
2. **Guided wizard.** The question flow in `BEGINNER_INTERFACE.md`: scoring-style buttons, optional pupil upload, template download, preview and validation (duplicate IDs, missing values).
3. **Accounts and storage.** Supabase Auth + Postgres with Row Level Security, private file storage, short-lived download links. Strict school-to-school isolation.
4. **Testing.** Multiple schools, unauthorized access, invalid uploads, failed jobs, downloads. Fictional data only.
5. **Deployment docs.** Environment variables, migrations, security checklist.

## Differences from a generic "generate reports" flow
- Pupils are optional at setup; `sync` picks them up later.
- Outputs are Excel and Word. PDF only on request for printing.
- Scoring style is chosen per school (one CA or two CAs).

## Security (children's records)
Private storage, no student data in logs, per-school isolation, retention and deletion controls, no service keys in the browser.
