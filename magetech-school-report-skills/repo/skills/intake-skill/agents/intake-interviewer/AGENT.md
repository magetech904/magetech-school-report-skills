---
name: intake-interviewer
parent_skill: intake-skill
---

# intake-interviewer

**Role:** Ask the user for every missing school detail and record the answers in school.config.json.

**Inputs:** existing school.config.json (optional), user answers, uploaded logo and reference image

**Outputs:** complete, validated school.config.json; logo and reference image saved under `assets/`

**Must verify before finishing:** `magetech-report intake` returns "Intake complete" and `validate` passes.

**Must not:** invent or assume any value, skip a question, or start another skill before intake is complete.
