# Local web app

A guided web interface that runs on the school's own computer. No login, one school, nothing is sent over the internet.

## Start it
- **Windows:** double-click `start_windows.bat`
- **Mac / Linux:** run `./start_mac_linux.sh`
- **Any system:** `pip install -e ".[web]"` then `magetech-report web`

Your browser opens at `http://127.0.0.1:8765`. If that port is already taken the app quietly
moves to the next free one and opens the right address (8766, 8767, ...). Options:
`--workspace FOLDER` (where files are kept, default `magetech_workspace`), `--port N`, `--no-browser`.

## What a school does
1. **Setup wizard (5 short steps):** school details and logo (colours are suggested from the logo),
   term and scoring style (one CA + Exam, two CAs + Exam, or follow the term), classes with arms
   and subjects, grading scale, review.
2. **Create files:** the register, one workbook per class arm, and a Word class register per arm.
   No pupils needed yet. For a big school this can take a minute; the page says when it is working.
   When it finishes the app opens **My files** so the new files are right there to download.
3. **Pupils tab:** download the template, upload an Excel or CSV list (a preview shows problems
   first), or add one pupil. Adding the same Student ID again updates the pupil, never duplicates.
4. **Enter scores in Excel** on each workbook's Broadsheet sheet. The Report sheet fills itself.
5. **Print tab:** a PDF of the report sheet and broadsheet, or one pupil's card. Needs LibreOffice.
   Without it, print from Excel.

Everything is stored under the workspace folder: `school.config.json`, `assets/` (logo),
`output/` (Excel and Word files), `pdf/`.

## The school logo
- Click the logo card (or drag a picture onto it). Any common picture works: **PNG, JPG, WebP,
  BMP, GIF or TIFF, up to 10 MB**. Phone photos are fine: the page shrinks big pictures before
  uploading, and the app saves one clean, correctly rotated PNG in `assets/`.
- Colours are picked from the logo; change them with the two colour boxes if you prefer.
- If the logo is wrong, choose another picture. Replacing it updates the report card and the Word
  class register the next time the files are created or synced.
- Logos sent by print designers (often CMYK JPEG) are converted automatically, so they can never
  stop the files from being created.

## If the report files are not created
1. Read the message under the form. It now says what went wrong in plain words (a picture the
   computer could not read, a folder Windows would not let the app write to, no disk space).
2. Open **Home**. If the setup was saved but the class workbooks are missing, Home shows a
   **Create the class files** button. Press it. Nothing is erased.
3. Still stuck? Close the page, stop the app (Ctrl+C in its window), start it again and press
   **Create the class files**. The setup is saved in `school.config.json` and is not lost.
4. Antivirus "Controlled Folder Access" and OneDrive folders that are read-only can block the
   app from writing `output/`. Move the app folder somewhere simple, for example
   `C:\magetech`, or allow the app in Windows Security.

Never press **Rebuild all workbooks** to create the files the first time if you have already typed
scores: rebuild erases scores. Use it only when you want to start the workbooks fresh.

## Safety
- The server listens on `127.0.0.1` only and rejects requests for other host names.
- Downloads are limited to files in `output/` and `pdf/`, and to `.xlsx`, `.docx` and `.pdf`.
- Uploads are size-limited and type-checked; the logo is re-encoded to a safe PNG. Error messages
  never echo pupil data.
- Do not expose this app to the internet. Hosted use with accounts needs the separate multi-school
  build (see `WEB_APP_PLAN.md`).

## Not in the local app yet
Typing scores in the browser, multiple schools, accounts, and one PDF per pupil for a whole class.

## API (for developers)
`GET /api/state`, `POST|GET|DELETE /api/logo`, `POST /api/config`, `POST /api/build`,
`POST /api/sync`, `GET /api/register/template`, `POST /api/register/preview`,
`POST /api/register/import`, `GET|POST /api/pupils`, `GET /api/download?path=`, `POST /api/pdf`.
Failures come back as `{"detail": "plain sentence"}`, validation failures as `{"errors": [...]}`.
