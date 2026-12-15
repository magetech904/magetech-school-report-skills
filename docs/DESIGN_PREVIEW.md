# v1.2 design preview (built in 1.2.0)

These pictures were the design mockups for **v1.2.0**; the app now implements this layout. The
sample school is the showcase school used throughout this repo, Fahad Memorial International
School (`examples/fmis-demo.config.json`): demo branding and the fictional demo pupils. In the real
app the crest, colours, school name, motto, session, term and pupils all come from each school's
own `school.config.json` and register.

## School-branded workspace (Home)

![Home dashboard](images/design/fmis-home-dashboard.png)

The web page takes the school's own colours after setup: primary and secondary colours from
`school.config.json` drive the buttons, active navigation, chips, chart bars and focus states,
and the colours are checked for readable contrast. The crest, school name and session/term are
shown in the sidebar and top bar.

- **Sidebar:** crest, school name, session / term; Home, Pupils, My files, Print, School setup,
  Help & guide; a reminder that files stay on this computer.
- **Home:** live tiles (pupils, class arms, subjects, workbooks, Word registers), **Quick
  actions** mapped to real jobs (pupil list, class files, print & PDF, school branding), a
  **Pupils by class arm** chart from the register counts, **Things to check** built from the
  app's real state (pupils not placed, LibreOffice missing, files up to date) and **Recent
  pupils**.
- **In 1.2:** "Download all" (ZIP of the class workbooks and Word registers), a top search box,
  and a **Date added** column so "Recent pupils" is by date — all implemented in this release.

## Word class register

![Word class register](images/design/fmis-class-register.png)

The register stays a Word document, but **one document per class**, named after the class, with a
**section per arm** inside it. Each arm starts on a new page and keeps its own table and signature
lines. Compared with 1.1.1:

- header with the school crest, name, motto, address and phones, in school colours;
- **Class** column alongside **S/N**, **Student ID** and **Student Name**, so every row shows
  names, ID and class on its own (e.g. `Grade 1 A`);
- **Session | Term | arms · pupils** line for the class, **Class Teacher / Head Teacher**
  signature lines for each arm, and a `Page 1 of N` footer;
- a self-describing file name, e.g. `Grade 1 - Class Register - 2026-2027 Term 2.docx`.
  A class with only one arm gets a single section; report cards and broadsheets stay one workbook
  per arm.

## What v1.2 delivered

1. **Theme engine and new shell/dashboard** — school colours + crest applied across the whole
   web page; the dashboard layout above.
2. **Branded Word class register** — one document per class (a section per arm), Class column,
   per-arm signature lines, school branding, well-named file.
3. **Excel pupil-list upload template** — "How to use" sheet plus a "Pupils" sheet with Class
   and Arm dropdowns filled from the school's setup (upload stays Excel/CSV).
4. **File naming with session and term** — e.g. `Grade 1 A - Report Card & Broadsheet -
   2026-2027 Term 2.xlsx`; existing workbooks are renamed in place (scores kept) and a new term
   creates a fresh set instead of overwriting the last one.
5. **Download all (ZIP)** from My files.
6. **Date added** in the master register, used for "Recent pupils".

Register decisions built: one Word document per class with a section per arm, the Class column,
and signature lines for each arm. Still open for a later release: one PDF per pupil for a whole
class.
