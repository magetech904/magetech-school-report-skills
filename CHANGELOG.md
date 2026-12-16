# Changelog

## 2.0.1
- **Fresh cloud reads (cache bypass).** Vercel Blob caches files, and an overwritten or newly
  written file can be served stale from the cache for up to 60 seconds. That showed up in the
  first live signup: the new school existed, but `/api/schools/<code>` and its state returned 404
  for a moment on another instance. Reads now use a private delivery URL with `?cache=0`
  (`cloud.fresh_get`), the same bypass the Vercel JS SDK uses for `useCache: false` (the Python
  SDK has no such option, but accepts delivery URLs and keeps the query string). The store id is
  read from `BLOB_STORE_ID` or the read-write token. If no store id is available, the plain
  read is used. This makes the registry, the school lookup, the password file and every synced
  workspace file immediately visible on every instance.
- Tests: 3 new checks for the cache-bypass URL, store-id derivation and not-found handling
  (10 portal tests, 97 total).

## 2.0.0
- **Multi-school portal (hosted Vercel app).** The home page is now a landing page with
  **Set up your school** (self-signup: school name, school code, email, password) and
  **Open your school** (enter your school code). Every school gets its own path,
  `https://<project>.vercel.app/s/<school-code>/`, its own **private password**, and its own
  workspace in the private Vercel Blob store under `schools/<school-code>/`. New schools start
  blank, so the setup wizard opens for them; schools cannot read or change each other's data
  (separate storage prefix, password hash and session secret; cookies scoped to `/s/<code>/`).
- The school report workspace is unchanged once inside: same Home, Pupils, My files, Print,
  School setup, Help & guide, and the same onboarding wizard for a new school.
- `registry.json` in the private Blob store lists schools (name, email, code; no passwords). The
  password hash stays inside each school's own workspace (`.web-auth.json`); session cookies are
  signed per school and scoped to its path.
- **Existing single-school deployment moves automatically.** Files under the old `workspace/`
  folder are moved to `schools/<code>/` and registered on first use, keeping the setup, logo,
  files and the old password. For Fahad Memorial the code becomes `fahad-memorial`, so its new
  address is `/s/fahad-memorial/`.
- Self-signup rules: school code 3–40 lower-case letters/numbers/dashes (suggested from the
  school name, editable), valid email, password of 8+ characters, unique code (409 if taken),
  reserved words refused, and a limit of 10 new schools per connection per 10 minutes
  (`MAGETECH_MAX_SCHOOLS` caps the total, default 500). Signup logs the new school in; no email
  verification yet (the email is stored for the owner's records).
- The single-school local app and `magetech-report web` are unchanged (still one school on your
  PC, same login page and password). Only the hosted Vercel entry point (`app.py`) is the
  multi-school portal. `create_vercel_app` (single-school cloud mode) stays for compatibility.
- 7 new portal tests (94 total) with a fake private Blob store: landing + signup + blank wizard,
  own path and cookie, setup/build under the school's prefix, two schools isolated (data, cookies
  and passwords do not cross), fresh-instance persistence, legacy `workspace/` migration keeping
  the old password, signup validation/duplicate codes, relative UI API paths, host filter.

## 1.4.1
- **Fix the Vercel deployment.** Vercel installs the project's *base* dependencies from
  `pyproject.toml` (the `web`/`host` extras are not installed there), so the first deployment
  failed at start-up with 500 because FastAPI, `python-multipart` and the `vercel` Blob SDK were
  missing. `fastapi`, `python-multipart` and `vercel` are now main dependencies; `web` keeps
  `uvicorn` only. `pip install -e .` locally now brings the web API too; `pip install -e ".[web]"`
  still works as before.
- Vercel deploy notes: the CLI links the repo and adds `.env*` and `.vercel` to `.gitignore`
  (now in the project's `.gitignore` too).

## 1.4.0
- **Vercel hosting with private Vercel Blob storage.** New root `app.py` entry point and
  `vercel.json`; `requirements.txt` for the Vercel Python runtime; `web/cloud.py` mirrors the whole
  workspace (school config, logo, pupils, Excel/Word files, PDFs, password file) from/to a
  **private** Vercel Blob store around each request: pull → run the unchanged report engine → push
  only changed files and delete removed ones → send the response. Files persist across requests,
  cold starts and redeployments, so the app stays online when the owner's PC is off. Unchanged
  reads do not re-upload. Storage failures return plain 503/500 messages instead of losing data
  silently. `*.vercel.app` hosts are allowed; `MAGETECH_ALLOWED_HOSTS` covers a later custom
  domain. Full guide: `docs/DEPLOY_VERCEL.md`.
- On Vercel the access password is set with the `MAGETECH_WEB_PASSWORD` environment variable;
  first-run creation stays localhost-only, so a stranger cannot claim a fresh deployment. Session
  cookies and the password file travel through Blob, so sessions survive cold starts (the auth
  store now reloads when the synced file changes).
- `vercel` package added as an optional local extra (`pip install -e ".[host]"`) and in
  `requirements.txt`; `.vercel/` git-ignored.
- 5 new cloud-mode tests (87 total), using a fake in-memory Blob store: fresh-instance
  persistence of password/logo/setup/workbook/pupils, no re-upload on reads, deletion of replaced
  files, clean 503/500 storage-failure messages, Vercel host allow-list.

## 1.3.0
- **Shared access password.** One password protects the whole workspace: a first-run screen on the
  computer that runs the app creates it (only localhost may create the first password, so a
  visitor on a public link cannot claim the workspace), or set it with
  `magetech-report password` / `MAGETECH_WEB_PASSWORD`. It is stored only as a salted
  PBKDF2-HMAC-SHA256 hash in `magetech_workspace/.web-auth.json`. Sessions are signed, HttpOnly,
  SameSite=Lax cookies (Secure behind HTTPS/proxy, 7 days); wrong passwords are rate-limited;
  changing the password signs every device out. A **Sign out** button is in the sidebar.
- **Free online access with Cloudflare Tunnel.** `start_windows_tunnel.bat` and
  `start_mac_linux_tunnel.sh` start the app on `127.0.0.1:8765` and a Cloudflare quick tunnel,
  printing a free `https://<random>.trycloudflare.com` link — no account, no domain, no server.
  `*.trycloudflare.com` hosts are accepted; extra hosts can be added with
  `MAGETECH_ALLOWED_HOSTS`. The app still listens on localhost only; the tunnel runs on the same
  computer. The link changes on every restart and only works while the computer and the tunnel
  window stay on.
- `magetech-report web --strict-port` fails cleanly instead of picking another port when the
  tunnel scripts need 8765.
- Security headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`,
  `X-Frame-Options: SAMEORIGIN`).
- 10 new auth/hosting tests (82 total).

## 1.2.0
- **New school-branded web workspace ("Crest").** White sidebar with the school crest, name and
  session/term; top bar with search, date and session/term chip; Home dashboard with live tiles
  (pupils, class arms, subjects, workbooks, Word registers), Quick actions, a **Pupils by class
  arm** chart, **Things to check** built from the app's real state and **Recent pupils**. All
  colours come from the school's own primary/secondary colours (derived tints, readable contrast);
  the crest becomes the sidebar logo, avatar and browser icon. The setup wizard has a live
  report-header preview. New **Help & guide** tab and a **School setup** summary.
- **Word class register is now one document per class**, named after the class
  (`Grade 1 - Class Register - 2026-2027 Term 2.docx`), with a **section per arm**: each arm starts
  on a new page and keeps its own table and Class Teacher / Head Teacher signature lines. Added a
  **Class** column, school-coloured header, running header on later pages and page numbers.
- **Excel pupil-list template** (`Pupil List Template - <School> - <Session>.xlsx`): "How to use"
  sheet plus "Pupils" sheet with Class/Arm dropdowns from the setup; plus **Download current pupil
  list**. Example rows in the template are never imported.
- **Date Added** column in the master pupil register; "Recent pupils" is ordered by date added and
  the date is kept when a pupil is updated.
- **Clear file names** with school, class/arm, session and term, e.g.
  `output/Grade 1/Grade 1 A - Report Card & Broadsheet - 2026-2027 Term 2.xlsx`,
  `Student Register - <School> - 2026-2027.xlsx`, `pdf/Grade 1 A - Report Card - Ada Obi -
  2026-2027 Term 2.pdf`. Existing 1.1.x files are renamed in place on first use (typed scores
  kept); a new term creates a fresh set and leaves the previous term's files alone.
- **Download all (ZIP)** of the master register, current-term class workbooks and class registers.
- Print tab lists existing PDFs; single-pupil PDF is the report card page only, named after pupil.
- Demo rebuilt with the new names. 12 new tests cover naming, register sections, template import,
  Date Added, ZIP, term change and migration (70 tests in total).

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
