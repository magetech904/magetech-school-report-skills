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
- **Student register** (`Student_Register.xlsx`): single source of truth for name, ID, class and arm. Duplicate IDs are highlighted, class and arm come from dropdowns.
- **One workbook per class arm**, inside one folder per class (e.g. `Prep 1/Prep1Upper.xlsx`):
  - **Report**: the first sheet. One A4 report card, centered, fitted to one page. Pick a pupil ID and the whole card updates.
  - **Broadsheet**: pupils across the columns, subjects down the rows, four rows per subject (1st CA 20, 2nd CA 20, Exam 60, Total 100). Totals, percentage, position (ties share a rank) and grade are formulas. Score cells reject invalid entries.
  - **Traits**: psychomotor skills, effective areas (1 to 5) and teacher and head teacher remarks per pupil.
  - **Register**: copy of the pupils for this arm, synced from the master.
  - **Settings**: school details, term dates, staff names and the grading scale.
- **Word class register** per arm, generated from the master register.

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
For schools with no technical staff. Double-click `start_windows.bat` (or run `./start_mac_linux.sh`). A page opens in your browser and walks you through setup in plain steps, then lets you add pupils, download your Excel and Word files, and print. Pupils can be added later. If port 8765 is already in use it opens on the next free port. Details: [docs/LOCAL_APP.md](docs/LOCAL_APP.md).

## Quick start (command line)
```bash
git clone https://github.com/<your-account>/magetech-school-report-skills.git
cd magetech-school-report-skills
pip install -e .

# build the demo (fictional pupils)
magetech-report demo examples/fmis-demo.config.json --out demo
```
Open `demo/Prep 1/Prep1Upper.xlsx`. The first sheet is the report card.

## Use it for your own school
1. **Intake.** The tool lists every detail it still needs (name, logo, motto, colors, address, phones, session, term, scoring style, classes, arms, grading scale, subjects). An AI agent asks you these in plain language.
   ```bash
   magetech-report intake school.config.json
   ```
2. **Build.** Creates `Student_Register.xlsx`, one folder per class, one workbook per arm, and a Word class register per arm. **The register can be empty.** Existing workbooks are never overwritten.
   ```bash
   magetech-report build school.config.json --out output
   ```
3. **Add pupils whenever you are ready.** Type or paste them into `Student_Register.xlsx`, then sync. Names and IDs flow into every broadsheet, report card and Word class register. Pupils whose class or arm is not in the setup are listed so nothing is lost silently.
   ```bash
   magetech-report sync school.config.json --out output
   ```
4. **Enter scores** in each arm's `Broadsheet` sheet. The report card (first sheet) fills itself.
5. **Print.** Work stays in Excel. Only when you want paper, make a PDF of the report card and broadsheet (or one pupil's card):
   ```bash
   magetech-report pdf "output/Prep 1/Prep1Upper.xlsx" --out pdf
   magetech-report pdf "output/Prep 1/Prep1Upper.xlsx" --out pdf --pupil FMIS-3367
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
| Local web app (setup wizard, pupils, files, print) | Done: API tests plus a scripted run of the whole wizard in a simulated browser. 1.1.1 fixes CMYK/huge/WebP logos not generating files, stale logo paths, the pupil template download and the missing-files recovery path. Not yet checked by eye in Chrome/Edge |
| Verified in Microsoft Excel | Not yet. Built and previewed with LibreOffice |

See [docs/ROADMAP.md](docs/ROADMAP.md).

## Design preview (planned for v1.2)
A school-branded web workspace that takes the school's own colours and crest, a branded Word class
register (one document per class, a section per arm), a proper Excel pupil-list template and file
names that include the session and term.
These are **design mockups**, not screenshots of the current app; the sample branding is the
Fahad Memorial International School demo (fictional pupils).

![Planned Home dashboard](docs/images/design/fmis-home-dashboard.png)

See [docs/DESIGN_PREVIEW.md](docs/DESIGN_PREVIEW.md) for the Word class register mockup and the
planned scope.

## Troubleshooting
- **A logo will not upload.** Use PNG or JPG (WebP, BMP, GIF and TIFF also work). The page shrinks
  big phone photos itself; the limit is 10 MB. If a picture is still refused, open it and save it
  again as PNG, then choose it.
- **The report files did not appear.** Open **Home** and press **Create the class files** (shown
  when the setup is saved but the workbooks are missing). Files are under
  `magetech_workspace/output/`, one folder per class. If Windows or antivirus blocks the folder,
  move the app somewhere like `C:\magetech` and try again.
- **The browser page is blank or cannot connect.** Start the app again and use the address it
  prints; 8765 may already be used by another program, in which case the app picks the next port.
- **PDF printing is unavailable.** That needs LibreOffice on the computer. Print from Excel
  meanwhile; the report sheet is already set up for A4.
- **Nothing changed after a new logo or pupil.** The workbooks are files on the computer: press
  **Update from the register** in **My files**, or download the workbook again.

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
