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
| classes[].arms | yes | e.g. `["A","B"]`, produces Grade1A, Grade1B |
| grading[] | yes | Descending `min`; grading scale placeholder, confirm per school |
