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

## 1.2.0
Done: school-branded web workspace (theme colours and crest from `school.config.json`, dashboard
with live tiles, class-arm chart, things to check and recent pupils), branded Word class register
(one document per class, a section per arm, Class column and signature lines), Excel pupil-list
template with dropdowns plus current-list export, file names with session and term (existing files
renamed in place, scores kept; a new term gets a fresh set), Download-all ZIP and a "Date Added"
column. Design images: [DESIGN_PREVIEW.md](DESIGN_PREVIEW.md).
Next: one PDF per pupil for a whole class, MCP live-client test, check the web app by eye in
Chrome/Edge on a real school machine, verify the workbooks in Microsoft Excel. See
[DESIGN_PREVIEW.md](DESIGN_PREVIEW.md) for the images the release was built from.

## 1.3.0
Done: one shared access password for the web app (first-run on localhost, `magetech-report password`,
or `MAGETECH_WEB_PASSWORD`; salted PBKDF2 hash, signed HttpOnly cookies, Secure over HTTPS,
rate-limited login, sign-out, changing the password signs every device out); free online access
through a Cloudflare quick tunnel (`start_windows_tunnel.bat`, `start_mac_linux_tunnel.sh`,
`*.trycloudflare.com` hosts allowed, `MAGETECH_ALLOWED_HOSTS` for a later domain); security headers;
`web --strict-port`. One password means one shared workspace — multi-school hosting is a later,
separate build.
Next: multi-school hosting (one workspace per school), stable custom domain via a named tunnel or
small server, one PDF per pupil for a whole class, MCP live-client test, Excel verification.

## 1.4.0
Done: Vercel hosting (`app.py`, `vercel.json`, `requirements.txt`, `web/cloud.py`) with the
workspace in a private Vercel Blob store, so the app is always on and files persist without the
owner's PC; free `*.vercel.app` address; password from `MAGETECH_WEB_PASSWORD`; cloud pull/push
around each request; 5 cloud tests with a fake Blob store; deploy guide in `DEPLOY_VERCEL.md`.
Next: run the first real Vercel deployment with the owner's account and fix anything the live
Blob SDK/build shows; multi-school workspaces; custom domain; one PDF per pupil for a whole class.

## 2.0.0
Done: multi-school portal on Vercel — landing page with self-signup ("Set up your school": name,
school code, email, password) and "Open my school"; each school at `/s/<code>/` with its own
password and its own private workspace under `schools/<code>/` in the private Blob store; new
schools start blank and use the existing setup wizard; separate cookies, password hashes and
storage prefixes (schools cannot open each other's data); registry of schools (no passwords in
it); legacy single-school `workspace/` moved automatically to `schools/<code>/` keeping files and
password (Fahad Memorial -> `/s/fahad-memorial/`); signup validation, unique codes, rate limit and
school cap; 7 portal tests (94 total). Local PC app remains single-school.
Next: email verification/recovery for school passwords; owner/admin view to manage schools; custom
domain; one PDF per pupil for a whole class. (Live multi-school deploy, Fahad migration and a real
signup were verified on Vercel; a cache-bypass fix followed in 2.0.1.)
