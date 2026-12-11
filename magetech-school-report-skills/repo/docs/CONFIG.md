# school.config.json

| Field | Required | Notes |
|---|---|---|
| school.name | yes | Printed in report header |
| school.motto | no | Under the name |
| school.logo_path | no | PNG/JPG, placed top-left of report |
| school.address, school.phones | yes | Footer/header contact line |
| colors.primary / secondary / text | yes | Hex `#RRGGBB` |
| academic.session | yes | e.g. `2026/2027` |
| academic.term | yes | 1, 2 or 3 |
| classes[].name | yes | e.g. `Grade 1`, `Prep 2` |
| classes[].arms | yes | e.g. `["A","B"]`, produces Grade1A, Grade1B |
| grading[] | yes | Descending `min`; grading scale placeholder, confirm per school |
