# Local web app

A guided web interface that runs on the school's own computer. No login, one school, nothing is sent over the internet.

## Start it
- **Windows:** double-click `start_windows.bat`
- **Mac / Linux:** run `./start_mac_linux.sh`
- **Any system:** `pip install -e ".[web]"` then `magetech-report web`

Your browser opens at `http://127.0.0.1:8765`. Options: `--workspace FOLDER` (where files are kept, default `magetech_workspace`), `--port N`, `--no-browser`.

## What a school does
1. **Setup wizard (5 short steps):** school details and logo (colours are suggested from the logo), term and scoring style (one CA + Exam, two CAs + Exam, or follow the term), classes with arms and subjects, grading scale, review.
2. **Create files:** the register, one workbook per class arm, and a Word class register per arm. No pupils needed yet.
3. **Pupils tab:** download the template, upload an Excel or CSV list (a preview shows problems first), or add one pupil. Adding the same Student ID again updates the pupil, never duplicates.
4. **Enter scores in Excel** on each workbook's Broadsheet sheet. The Report sheet fills itself.
5. **Print tab:** a PDF of the report sheet and broadsheet, or one pupil's card. Needs LibreOffice. Without it, print from Excel.

Everything is stored under the workspace folder: `school.config.json`, `assets/` (logo), `output/` (Excel and Word files), `pdf/`.

## Safety
- The server listens on `127.0.0.1` only and rejects requests for other host names.
- Downloads are limited to files in `output/` and `pdf/`, and to `.xlsx`, `.docx` and `.pdf`.
- Uploads are size-limited and type-checked. Error messages never echo pupil data.
- Do not expose this app to the internet. Hosted use with accounts needs the separate multi-school build (see `WEB_APP_PLAN.md`).

## Not in the local app yet
Typing scores in the browser, multiple schools, accounts, and one PDF per pupil for a whole class.

## API (for developers)
`GET /api/state`, `POST /api/logo`, `POST /api/config`, `POST /api/build`, `POST /api/sync`, `GET /api/register/template`, `POST /api/register/preview`, `POST /api/register/import`, `GET|POST /api/pupils`, `GET /api/download?path=`, `POST /api/pdf`.
