---
name: broadsheet-generator
parent_skill: broadsheet-skill
---

# broadsheet-generator

**Role:** Create ClassArm.xlsx with Broadsheet sheet fed from the register.

**Inputs:** school.config.json, register, subject list, term

**Outputs:** Grade1A.xlsx etc.

**Must verify before finishing:** four rows per subject, correct max marks for the term, formulas live

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
