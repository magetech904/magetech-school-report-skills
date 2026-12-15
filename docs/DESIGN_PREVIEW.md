# Design preview for v1.2 (planned)

These pictures are **design mockups** for the next release, not screenshots of the app as it is
today. The sample school is the showcase school used throughout this repo,
Fahad Memorial International School (`examples/fmis-demo.config.json`): demo branding and the
fictional demo pupils. In the real app the crest, colours, school name, motto, session, term and
pupils all come from each school's own `school.config.json` and register.

## School-branded workspace (Home)

![Planned Home dashboard](images/design/fmis-home-dashboard.png)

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
- **New in 1.2:** "Download all" (ZIP of the class workbooks and Word registers), a top search
  box, and a **Date added** column so "Recent pupils" is by date.

## Word class register

![Planned Word class register](images/design/fmis-class-register.png)

The register stays a Word document, one per class arm. Compared with 1.1.1:

- header with the school crest, name, motto, address and phones, in school colours;
- **Class** column alongside **S/N**, **Student ID** and **Student Name**, so the document shows
  names, ID and class on its own;
- **Session | Term | pupil count** line, **Class Teacher / Head Teacher** signature lines and a
  page footer;
- a self-describing file name, e.g.
  `Prep 1 Upper - Class Register - 2026-2027 Term 2.docx`.

## Planned v1.2 scope

1. **Theme engine and new shell/dashboard** — school colours + crest applied across the whole
   web page; the approved dashboard layout above.
2. **Branded Word class register** — Class column, signature lines, school branding, well-named
   file.
3. **Excel pupil-list upload template** — "How to use" sheet plus a "Pupils" sheet with Class
   and Arm dropdowns filled from the school's setup (upload stays Excel/CSV).
4. **File naming with session and term** — e.g. `Grade 1 A - Report Card & Broadsheet -
   2026-2027 Term 2.xlsx`; existing workbooks are renamed in place (scores kept) and a new term
   creates a fresh set instead of overwriting the last one.
5. **Download all (ZIP)** from My files.
6. **Date added** in the master register, used for "Recent pupils".

Still to confirm before implementation: whether one Word register is kept per class arm or per
class, and the final column set for the register.
