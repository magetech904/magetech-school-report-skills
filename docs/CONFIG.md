# school.config.json

| Field | Required | Notes |
|---|---|---|
| school.name | yes | Printed in report header |
| school.motto | no | Under the name |
| school.logo_path | no | Any common image (PNG, JPG, WebP, BMP, GIF, TIFF). The web app stores a normalised PNG in `assets/` and places it at the top of the report; if the named file is missing, another `assets/logo.*` is used |
| school.address, school.phones | yes | Footer/header contact line |
| colors.primary / secondary / text | yes | Hex `#RRGGBB` |
| academic.session | yes | e.g. `2026/2027` |
| academic.term | yes | 1, 2 or 3 |
| academic.assessment_style | yes | `one_ca` (CA 40 + Exam 60), `two_ca` (20 + 20 + 60) or `auto` (1st term one CA, 2nd/3rd two CAs) |
| academic.term_ends, academic.next_term_begins | no | Printed on the report card |
| staff.class_teacher, staff.head_teacher | no | Printed under the remarks |
| arm_capacity | no | Pupil columns per arm workbook (default 40). Raise it for bigger arms |
| subjects.<class> | yes | Subject names for each class |
| classes[].name | yes | e.g. `Grade 1`, `Prep 2` |
| classes[].arms | yes | e.g. `["A","B"]`, produces `Grade 1 A`, `Grade 1 B` workbooks and one class register with a section per arm |
| grading[] | yes | Descending `min`; grading scale placeholder, confirm per school |

## How the setup drives the files
- `school.name` and `academic.session` appear in the pupil register and template names.
- `academic.term` and `academic.session` appear in class workbook, class register, PDF and ZIP names
  (e.g. `2026-2027 Term 2`). Changing the term starts a fresh set of class files and leaves the
  previous term's files in place.
- `classes[].name` / `arms` decide the class folders, workbook names and the sections inside each
  Word class register.
- `colors.primary` / `secondary` colour the report cards, broadsheets, Word registers **and the web
  page** after setup; `colors.text` is kept for compatibility and not used as the page's body colour.
- `school.logo_path` is the crest on the report card, the Word register and the web page; a missing
  path falls back to any `assets/logo.*` file.
