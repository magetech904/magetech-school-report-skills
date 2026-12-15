---
name: register-validator
parent_skill: register-skill
---

# register-validator

**Role:** Audit the register for errors.

**Inputs:** the pupil register (`Student Register - <School> - <Session>.xlsx`)

**Outputs:** validation report (duplicates, unknown class/arm, blanks)

**Must verify before finishing:** report lists every offending row

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
