# Magetech School Report Skills

**Open-source skills and agents that build automated, print-ready Excel report cards for schools.**
Built by [Magetech Inc](https://github.com/). Designed to be driven by any AI agent or MCP client, and usable from the command line.

A school gives its details once. The system produces a master student register, one workbook per class arm (report card, broadsheet, traits, register, settings), and a Word class register. Update the register and everything downstream follows.

> **Showcase note:** the demo below uses the branding of Fahad Memorial International School as a sample school.
> All pupils and scores in the demo are **fictional**. No real pupil data is in this repository.

| Report card (first sheet) | Broadsheet |
|---|---|
| ![Report card](docs/images/report-card.png) | ![Broadsheet](docs/images/broadsheet.png) |

| Student register | Word class register |
|---|---|
| ![Register](docs/images/student-register.png) | ![Class register](docs/images/class-register.png) |

## What you get
- **Pupil register** (`Student Register - <School> - <Session>.xlsx`): single source of truth for name, ID, class, arm and the date each pupil was added. Duplicate IDs are highlighted, class and arm come from dropdowns.
- **One workbook per class arm**, inside one folder per class (e.g. `Prep 1/Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx`):
  - **Report**: the first sheet. One A4 report card, centered, fitted to one page. Pick a pupil ID and the whole card updates.
  - **Broadsheet**: pupils across the columns, subjects down the rows, four rows per subject (1st CA 20, 2nd CA 20, Exam 60, Total 100). Totals, percentage, position (ties share a rank) and grade are formulas. Score cells reject invalid entries.
  - **Traits**: psychomotor skills, effective areas (1 to 5) and teacher and head teacher remarks per pupil.
  - **Register**: copy of the pupils for this arm, synced from the master.
  - **Settings**: school details, term dates, staff names and the grading scale.
- **Word class register** — one document per class, named after the class
  (`Grade 1 - Class Register - 2026-2027 Term 2.docx`), with a section per arm. Each arm has its own
  table (S/N, Student ID, Student Name, Class), its own Class Teacher / Head Teacher signature
  lines and starts on a new page.
- **Excel pupil-list template** (`Pupil List Template - <School> - <Session>.xlsx`) with Class / Arm
  dropdowns, a "How to use" sheet, and a "Download current pupil list" export.
- **Clear file names everywhere** — school, class/arm, session and term are in the names; a new term
  makes a fresh set and never overwrites the previous term's files.

## Scoring styles
Each school picks its style once (`academic.assessment_style`). The intake asks for it.
| Style | Components |
|---|---|
| `one_ca` | one CA over 40 + Exam 60 = 100, any term |
| `two_ca` | CA1 20 + CA2 20 + Exam 60 = 100, any term |
| `auto` | follow the term: 1st term `one_ca`, 2nd and 3rd term `two_ca` |

## Requirements
- Python 3.10 or newer
- Microsoft Excel or LibreOffice to open the workbooks
- Optional, for previews and PDF export: LibreOffice (`soffice`) and `pdftoppm` (poppler)
- For the web app: any modern browser. School logo: PNG, JPG, WebP, BMP, GIF or TIFF up to 10 MB
  (large phone photos are shrunk automatically)

## Easiest way: the local web app
For schools with no technical staff. Double-click `start_windows.bat` (or run `./start_mac_linux.sh`). A page opens in your browser and walks you through setup in plain steps; the workspace then takes the school's own colours and crest and shows a Home dashboard with pupils, class files, a quick-action panel, a pupils-by-class-arm chart, things to check and recent pupils. Add pupils (template + upload or one by one), download the Excel and Word files or everything as a ZIP, and print. Pupils can be added later. If port 8765 is already in use it opens on the next free port. Details: [docs/LOCAL_APP.md](docs/LOCAL_APP.md).

### Put it online for free (one shared password)
To let people open the app from outside this computer, with no domain and no server to rent:
double-click `start_windows_tunnel.bat` (or run `./start_mac_linux_tunnel.sh`). It starts the app
and a free **Cloudflare Tunnel**, then prints a public link like
`https://something.trycloudflare.com` — no Cloudflare account, no domain, no cost. The link works
only while this computer and the two windows stay on, and it changes each time you restart.

The app now asks for **one shared access password**. The first time, open
`http://127.0.0.1:8765` on this computer and create the password **before** sharing the public
link; every visitor then enters that same password. It is kept only as a salted hash in
`magetech_workspace/.web-auth.json`. Change it any time with `magetech-report password`; changing
it signs every device out. Forgot it? Run `magetech-report password` on the computer that runs the
app. The password can also be set with the `MAGETECH_WEB_PASSWORD` environment variable.

**One password means one shared workspace:** everyone with the link sees and edits the same school
setup and pupils. That suits one school; for several schools, run one copy per school. When you
later get a domain, use a named Cloudflare tunnel or a small server and set
`MAGETECH_ALLOWED_HOSTS=yourdomain.com`.

### Host it on Vercel (free `*.vercel.app` address, always on, many schools)
The tunnel above stops when your PC is off. To keep the app online all the time, run it on
**Vercel**: the app is served by Vercel and every school's workspace is kept in a **private Vercel
Blob store**. You get a landing page at `https://your-project.vercel.app` where a school clicks
**Set up your school** (school name, school code, email, password) and gets its own address
`https://your-project.vercel.app/s/<school-code>/`, its own password and its own data. New
schools start blank and go through the setup wizard; schools cannot see or change each other's
data. A school that already exists opens it from **Open your school** with its code. An older
single-school deployment is moved to `/s/<code>/` automatically on first use (Fahad Memorial ->
`/s/fahad-memorial/`), keeping its setup, files and old password.

You need a free Vercel account. Vercel does not sell domains; a `*.vercel.app` address is free,
and you can add your own domain later. Full guide: [docs/DEPLOY_VERCEL.md](docs/DEPLOY_VERCEL.md).
Short version, in the repo folder:

```bash
npx vercel login
npx vercel link                                  # create a new project
npx vercel blob create-store magetech-files --access private --yes
npx vercel --prod
```

Open the printed `https://<project>.vercel.app` address: new schools use **Set up your school**,
existing schools use **Open your school** (school code + their own password). No
`MAGETECH_WEB_PASSWORD` is needed for the multi-school portal — each school chooses its password
at signup. PDF printing needs LibreOffice and is not available on Vercel; Excel/Word files and ZIP
downloads work. The **local PC app stays single-school** (your own workspace on your PC); the
hosted portal is the multi-school one.

## Quick start (command line)
```bash
git clone https://github.com/magetech904/magetech-school-report-skills.git
cd magetech-school-report-skills
pip install -e .

# build the demo (fictional pupils)
magetech-report demo examples/fmis-demo.config.json --out demo
```
Open `demo/Prep 1/Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx`. The first sheet is the report card.

Already have the folder (for example from **Code → Download ZIP**)? Unzip it, open a terminal inside the folder, and start from the `pip install` line — no `git clone` needed. To also run the web app from that terminal, use `pip install -e ".[web]"` and then `magetech-report web` (or just double-click `start_windows.bat` on Windows).

## Use it for your own school
1. **Intake.** The tool lists every detail it still needs (name, logo, motto, colors, address, phones, session, term, scoring style, classes, arms, grading scale, subjects). An AI agent asks you these in plain language.
   ```bash
   magetech-report intake school.config.json
   ```
2. **Build.** Creates the pupil register (`Student Register - <School> - <Session>.xlsx`), one folder per class, one workbook per arm, and one Word class register per class. **The register can be empty.** Existing workbooks are never overwritten.
   ```bash
   magetech-report build school.config.json --out output
   ```
3. **Add pupils whenever you are ready.** Type or paste them into the pupil register (or fill the Excel template and upload it), then sync. Names, IDs and Date Added flow into every broadsheet, report card and Word class register. Pupils whose class or arm is not in the setup are listed so nothing is lost silently.
   ```bash
   magetech-report sync school.config.json --out output
   ```
4. **Enter scores** in each arm's `Broadsheet` sheet. The report card (first sheet) fills itself.
5. **Print.** Work stays in Excel. Only when you want paper, make a PDF of the report card and broadsheet (or one pupil's card):
   ```bash
   magetech-report pdf "output/Prep 1/Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx" --out pdf
   magetech-report pdf "output/Prep 1/Prep 1 Upper - Report Card & Broadsheet - 2026-2027 Term 2.xlsx" --out pdf --pupil DEMO-103
   ```
   Needs LibreOffice installed.

## Skills and agents
| Skill | Purpose | Agents |
|---|---|---|
| [intake-skill](skills/intake-skill) | Asks for every school detail, writes the config. Runs first | intake-interviewer |
| [register-skill](skills/register-skill) | Student register, validation, sync, Word class register | register-builder, register-validator, register-sync, class-register-doc |
| [broadsheet-skill](skills/broadsheet-skill) | Class-arm broadsheet, score validation, totals, positions | broadsheet-generator, score-validator, ranking-calculator |
| [report-skill](skills/report-skill) | Print-ready report card design | report-designer, remark-writer, print-checker |
| [automation-skill](skills/automation-skill) | Folders, bulk PDF export, sync | folder-scaffolder, bulk-pdf-exporter, sync-orchestrator |

Every skill has `SKILL.md` (instructions), `manifest.json` (machine-readable contract) and `agents/<name>/AGENT.md`. The registry [skills.json](skills.json) is the entry point for agents.

## Use with AI agents and MCP
- Point your agent at `skills.json` and [AGENTS.md](AGENTS.md).
- An optional MCP server is in [mcp/server.py](mcp/server.py) (`pip install -e .[mcp]`). **Experimental:** it has not yet been tested against a live MCP client.
- See [docs/INTEGRATION.md](docs/INTEGRATION.md).

## Project status
| Area | Status |
|---|---|
| Intake, config validation, term logic, folder scaffold | Done, tested |
| Student register, arm workbook, report card, Word class register | Done, tested |
| Build with an empty register, then `sync` pupils in later | Done, tested |
| Scoring style choice (one CA or two CAs) | Done, tested |
| PDF of report card and broadsheet (whole class sheet or one pupil) | Done, tested with LibreOffice |
| Register sync into an arm's Register sheet | Done, tested |
| One PDF per pupil for a whole class in one go | Not finished |
| MCP server | Written, not tested with a live client |
| School-branded web workspace (v1.2): sidebar, dashboard, school-colour theme, crest/favicon, search, Help & guide | Done: API tests plus the real page script run against the live API in a Node DOM harness. Not yet checked by eye in Chrome/Edge |
| Word class register: one document per class, a section per arm, Class column, signature lines | Done, tested |
| Excel pupil-list template (How to use + Pupils, dropdowns) and current-list export | Done, tested |
| Date Added column and "Recent pupils" by date | Done, tested |
| File names with school, class/arm, session and term; 1.1.x files renamed in place | Done, tested |
| Download all (ZIP) | Done, tested |
| Shared access password (one password) + free Cloudflare Tunnel startup scripts | Done: password gate covered by auth tests; the tunnel itself is started on the user's computer (Cloudflare's free quick tunnel, link changes each restart) |
| Vercel hosting (free `*.vercel.app`, always on) with private Vercel Blob storage | Done: cloud tests with a fake Blob store; deployed live at `magetech-school-report-skills.vercel.app` and verified (login, files, downloads, cache-fresh reads) |
| Multi-school portal (v2.0): landing page, self-signup, one private workspace and password per school at `/s/<code>/`, legacy single-school moved automatically | Done: 10 portal tests, 97 tests in total; live signup, isolation and Fahad migration verified on Vercel; local PC app remains single-school |
| Verified in Microsoft Excel | Not yet. Built and previewed with LibreOffice |

See [docs/ROADMAP.md](docs/ROADMAP.md).

## The v1.2 workspace
The local web app is now a school-branded workspace: the page takes the school's own colours after
setup, with its crest in the sidebar and as the browser icon. Home shows live tiles, quick actions,
a pupils-by-class-arm chart, things to check and recent pupils. These are the design images the
release was built from; the sample branding is the Fahad Memorial International School demo
(fictional pupils), and any school's own colours and crest replace it automatically.

![Home dashboard](docs/images/design/fmis-home-dashboard.png)

See [docs/DESIGN_PREVIEW.md](docs/DESIGN_PREVIEW.md) for the Word class register image and the
v1.2 scope.

## Troubleshooting
- **A logo will not upload.** Use PNG or JPG (WebP, BMP, GIF and TIFF also work). The page shrinks
  big phone photos itself; the limit is 10 MB. If a picture is still refused, open it and save it
  again as PNG, then choose it.
- **The report files did not appear.** Open **Home** and press **Create the class files** (shown
  when the setup is saved but the workbooks are missing) or check **Things to check**. Files are
  under `magetech_workspace/output/`, one folder per class, named with the class/arm and
  `2026-2027 Term 2`. If Windows or antivirus blocks the folder, move the app somewhere like
  `C:\magetech` and try again.
- **Where are my old files?** Upgrading from 1.1.x renames the old pupil register and class
  workbooks to the new names on first use, keeping typed scores. Old per-arm Word registers are
  replaced by the new per-class register. Changing the term creates a new set and leaves the
  previous term's files in place, marked "earlier term" in **My files**.
- **The browser page is blank or cannot connect.** Start the app again and use the address it
  prints; 8765 may already be used by another program, in which case the app picks the next port.
- **PDF printing is unavailable.** That needs LibreOffice on the computer. Print from Excel
  meanwhile; the report sheet is already set up for A4.
- **Nothing changed after a new logo or pupil.** The workbooks are files on the computer: press
  **Update from the register** in **My files**, or download the workbook again.
- **I forgot the access password.** Run `magetech-report password` in the app folder on the
  computer that runs the app (or open the app there and use the first-run screen only if no
  password has been set yet). The public link cannot reset it.
- **The public link stopped working.** The free Cloudflare link only lives while the app and the
  tunnel window are open on this computer; start `start_windows_tunnel.bat` again and share the new
  link. It changes on every restart — for a stable address you need a domain you own, or host on
  Vercel as described above.
- **The hosted page says "School not found" or "could not be read".** Check the school code in
  the link (`/s/<code>/`); the "Open your school" box on the landing page checks the code. If the
  whole page says the school list or cloud workspace could not be read, connect a **private** Blob
  store to the Vercel project and redeploy. See [docs/DEPLOY_VERCEL.md](docs/DEPLOY_VERCEL.md).
- **A school forgot its password.** There is no self-service reset yet; the owner can reset it
  on the computer with `magetech-report password` for the local app only. Hosted password reset is
  on the roadmap; until then keep the school's password safe when signing up.

## Design rules
1. School details come only from the config. Nothing school-specific is hardcoded in the code.
2. Formulas, never pasted values. Excel recalculates when inputs change.
3. The master register is the only place pupil names and IDs are typed.
4. The report header is centered: logo on top, then school name, motto, address and phones. See [docs/REPORT_LAYOUT.md](docs/REPORT_LAYOUT.md).
5. Real pupil data must never be committed. `real/` and `*.private.json` are git-ignored.

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Issues and pull requests are welcome.

## License
MIT. See [LICENSE](LICENSE).
