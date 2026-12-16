# Local web app

A guided web interface that runs on the school's own computer. No login, one school, nothing is sent over the internet.

## Start it
- **Windows:** double-click `start_windows.bat`
- **Mac / Linux:** run `./start_mac_linux.sh`
- **Any system:** `pip install -e ".[web]"` then `magetech-report web`

Your browser opens at `http://127.0.0.1:8765`. If that port is already taken the app quietly
moves to the next free one and opens the right address (8766, 8767, ...). Options:
`--workspace FOLDER` (where files are kept, default `magetech_workspace`), `--port N`, `--no-browser`.

## What the page looks like
After setup the workspace is **branded with the school**: its primary and secondary colours drive
the buttons, the active navigation, the chips, the chart and focus states (with a readable-contrast
check), and its crest appears in the sidebar, in the top bar and as the browser tab icon.

- **Sidebar:** crest, school name, session and term; **Home**, **Pupils**, **My files**, **Print**,
  **School setup**, **Help & guide**; a reminder that files stay on this computer.
- **Top bar:** search (pupils, classes, files), today's date and the session · term chip.
- **Home:** live tiles for pupils, class arms, subjects, workbooks and Word registers; **Quick
  actions** for the four everyday jobs; a **Pupils by class arm** chart; **Things to check**
  (pupils not in the setup, LibreOffice missing, missing files, no logo); and **Recent pupils**
  with the date each was added.
- **Help & guide:** a short guide to adding pupils, entering scores, printing and finding files.

## What a school does
1. **Setup wizard (5 short steps):** school details and logo (colours are suggested from the logo),
   term and scoring style (one CA + Exam, two CAs + Exam, or follow the term), classes with arms
   and subjects, grading scale, review. A live report-header preview shows the logo, school name,
   motto and colours as you go.
2. **Create files:** the pupil register, one workbook per class arm, and **one Word class register
   per class**. No pupils needed yet. For a big school this can take a minute; the page says when
   it is working. When it finishes the app opens **My files** so the new files are right there to
   download.
3. **Pupils:** download the **Excel template**, upload an Excel or CSV list (a preview shows
   problems first), or add one pupil. Adding the same Student ID again updates the pupil, never
   duplicates; its Date Added is kept. **Download current list** exports the pupils already
   registered. The template has a "How to use" sheet and a "Pupils" sheet with Class/Arm dropdowns
   filled from the school's setup.
4. **Enter scores in Excel** on each workbook's Broadsheet sheet. The Report sheet fills itself.
5. **My files / Print:** download one file, or **Download all (ZIP)** for the pupil register, the
   current term's class workbooks and class registers. The Print tab makes a PDF of the report
   card and broadsheet or one pupil's report card (needs LibreOffice); it also lists the PDFs
   already made.

Everything is stored under the workspace folder: `school.config.json`, `assets/` (logo),
`output/` (Excel and Word files), `pdf/`.

## File names
Every generated file says what it is. Examples for Fahad Memorial International School, 2026/2027,
Term 2:

```
output/
  Student Register - Fahad Memorial International School - 2026-2027.xlsx
  Prep 1/
    Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx
    Prep 1 - Class Register - 2026-2027 Term 2.docx
pdf/
  Prep 1 Upper - Report Card - TANKO RUKAYYA - 2026-2027 Term 2.pdf
  Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.pdf
```

Downloads keep these names: `Pupil List Template - <School> - <Session>.xlsx`,
`Pupil List - <School> - <Session>.xlsx`, and
`<School> - <Session> Term <n> - Report Files.zip`.

**Word class register:** one document per class, named after the class, with a section per arm.
Each arm starts on a new page and keeps its own table (S/N, Student ID, Student Name, **Class**)
and its own Class Teacher / Head Teacher signature lines. A class with one arm has one section.

**Changing the term:** the new term gets a fresh set of class workbooks and registers; the previous
term's files stay in `output/` (shown as "earlier term" in My files) and are never overwritten.
**Upgrading from 1.1.x:** the old pupil register and class workbooks are renamed to the new names
on first use, keeping typed scores; old per-arm Word registers are replaced by the new per-class
register.

## The school logo
- Click the logo card (or drag a picture onto it). Any common picture works: **PNG, JPG, WebP,
  BMP, GIF or TIFF, up to 10 MB**. Phone photos are fine: the page shrinks big pictures before
  uploading, and the app saves one clean, correctly rotated PNG in `assets/`.
- Colours are picked from the logo; change them with the two colour boxes if you prefer.
- If the logo is wrong, choose another picture or **Remove logo**. Replacing it updates the report
  card, the Word class register and the web page the next time the files are created or synced.
- Logos sent by print designers (often CMYK JPEG) are converted automatically, so they can never
  stop the files from being created.

## If the report files are not created
1. Read the message under the form. It says what went wrong in plain words (a picture the
   computer could not read, a folder Windows would not let the app write to, no disk space).
2. Open **Home**. **Things to check** lists what is missing; press **Create the class files** (or
   **Class files → Create files**). Nothing is erased.
3. Still stuck? Close the page, stop the app (Ctrl+C in its window), start it again and create the
   files again. The setup is saved in `school.config.json` and is not lost.
4. Antivirus "Controlled Folder Access" and OneDrive folders that are read-only can block the
   app from writing `output/`. Move the app folder somewhere simple, for example
   `C:\magetech`, or allow the app in Windows Security.

Never press **Rebuild all workbooks** to create the files the first time if you have already typed
scores: rebuild erases scores. Use it only when you want to start the workbooks fresh.

## Access password
The web app is protected by **one shared password** (there are no user accounts). The first time
you open it on the computer that runs it, the page asks you to create the password (at least 8
characters). Anyone who opens the app afterwards enters that same password. Use **Sign out** at the
bottom of the sidebar when using a shared computer.

- Change or reset it on the computer that runs the app:
  `magetech-report password` (or `magetech-report password --workspace magetech_workspace`).
  Changing the password signs every device out. If you forgot it, the same command sets a new one.
- The password is stored only as a salted PBKDF2 hash in `magetech_workspace/.web-auth.json`;
  sessions are signed, HttpOnly cookies that last 7 days, marked Secure when the page is served
  over HTTPS (for example through the tunnel). Five wrong tries delay the next try by a minute.
- First-run password creation is accepted only on this computer (localhost), so someone on the
  public link cannot claim the workspace before you have set the password.
- For scripts or hosting you can set the password with the `MAGETECH_WEB_PASSWORD` environment
  variable instead of using the page.

## Put it online for free (Cloudflare Tunnel)
No domain and no server needed: **double-click `start_windows_tunnel.bat`** (or run
`./start_mac_linux_tunnel.sh`). It starts the app on `http://127.0.0.1:8765` in its own window,
downloads the free Cloudflare tunnel client (`cloudflared`) the first time on Windows, and prints a
public link such as `https://something.trycloudflare.com`. Share that link and the access password
with the people who need it.

- **Create the access password first:** open `http://127.0.0.1:8765` on this computer and create
  the password, then share the public link. The link cannot be used to create the first password.
- **The link is temporary:** it works only while the app window and the tunnel window stay open on
  this computer, and it changes every time you start the tunnel. Keep this computer awake.
- **No account, no card:** this uses Cloudflare's free quick tunnel. Later, when you buy a domain,
  use a named Cloudflare tunnel (account + domain) or a small server and set
  `MAGETECH_ALLOWED_HOSTS=yourdomain.com`.
- **One password = one workspace:** everyone with the link sees and edits the same school setup and
  pupils. That is fine for one school; for several schools, run one copy of the app per school.
- **Cloudflare Pages/Workers cannot run this app** (static/JS only, no Python packages or
  persistent files). For **always-on hosting with a free stable `*.vercel.app` address**, use
  Vercel with a private Vercel Blob store — the app keeps its files there instead of on this
  computer, and the hosted version is **multi-school** (a landing page, self-signup, and one
  private workspace + password per school at `/s/<code>/`). The local PC app described in this
  file stays single-school. Full steps: [DEPLOY_VERCEL.md](DEPLOY_VERCEL.md).
- The tunnel connects from this computer to Cloudflare; the app itself still listens only on
  `127.0.0.1`, so nothing on your network is exposed directly.

## Safety
- The server listens on `127.0.0.1` only and rejects requests for other host names
  (`*.trycloudflare.com` is allowed for the tunnel; add your own with `MAGETECH_ALLOWED_HOSTS`).
- With the tunnel, every page and API call except the login screen needs the shared password.
- Downloads are limited to files in `output/` and `pdf/`, and to `.xlsx`, `.docx` and `.pdf`.
- Uploads are size-limited and type-checked; the logo is re-encoded to a safe PNG. Error messages
  never echo pupil data.
- `magetech_workspace/` is git-ignored so real school data is not committed by accident.
- Share the link and password only with people who should see the school's pupil data. One
  password protects one shared workspace; stop the tunnel window to take it offline.

## Not in the local app yet
Typing scores in the browser, multiple schools per app (one workspace each), separate user
accounts, and one PDF per pupil for a whole class.

## API (for developers)
`GET /login`, `GET /api/auth/status`, `POST /api/login`, `POST /api/logout`, `GET /api/state`,
`POST|GET|DELETE /api/logo`, `POST /api/config`, `POST /api/build`,
`POST /api/sync`, `GET /api/register/template`, `GET /api/register/export`,
`POST /api/register/preview`, `POST /api/register/import`, `GET|POST /api/pupils`,
`GET /api/download?path=`, `GET /api/download/all`, `POST /api/pdf`.
Failures come back as `{"detail": "plain sentence"}`, validation failures as `{"errors": [...]}`.
Every route except `/login`, `/api/auth/status`, `/api/login` and `/api/logout` returns 401 without
the access cookie (`/` redirects to `/login`).
Shape details are in [DESIGN_PREVIEW.md](DESIGN_PREVIEW.md) and the code (`src/magetech_report/naming.py`
is the single source of truth for file names).
