# Magetech School Report Skills

**Open-source skills and agents that build automated, print-ready Excel report cards for schools.**
Built by [Magetech Inc](https://github.com/magetech904). Designed to be driven by any AI agent or MCP client, and usable from the command line.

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

## Term rules (built in)
| Term | Components |
|---|---|
| 1st | CA 40 + Exam 60 = 100 |
| 2nd and 3rd | CA1 20 + CA2 20 + Exam 60 = 100 |

## Requirements
- Python 3.10 or newer
- Microsoft Excel or LibreOffice to open the workbooks
- Optional, for previews and PDF export: LibreOffice (`soffice`) and `pdftoppm` (poppler)

## Quick start
```bash
git clone https://github.com/<your-account>/magetech-school-report-skills.git
cd magetech-school-report-skills
pip install -e .

# build the demo (fictional pupils)
magetech-report demo examples/fmis-demo.config.json --out demo
```
Open `demo/Prep 1/Prep1Upper.xlsx`. The first sheet is the report card.

## Use it for your own school
1. Run the intake. It lists every detail still needed:
   ```bash
   magetech-report intake            # starts from nothing
   magetech-report intake school.config.json
   ```
   Details collected: school name, logo, motto, colors, address, phones, session, term, classes, arms, grading scale, subjects per class, and a reference image of your report card.
2. Validate: `magetech-report validate school.config.json`
3. Build folders: `magetech-report scaffold school.config.json --out output`
4. Build workbooks: see [docs/CONFIG.md](docs/CONFIG.md) and `examples/fmis-demo.config.json` for a complete config.

When an AI agent runs this repo, it starts with the **intake-skill** and asks you these questions. It never guesses.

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
| Student register, arm workbook, report card, Word class register | Done for the demo, tested (14 tests) |
| Register sync into an arm's Register sheet | Done, tested |
| Bulk PDF export for every pupil | Not finished |
| MCP server | Written, not tested with a live client |
| Verified in Microsoft Excel | Not yet. Built and previewed with LibreOffice |

See [docs/ROADMAP.md](docs/ROADMAP.md).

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
