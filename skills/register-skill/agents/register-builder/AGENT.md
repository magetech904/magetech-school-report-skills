---
name: register-builder
parent_skill: register-skill
---

# register-builder

**Role:** Create Student_Register.xlsx with a validated table.

**Inputs:** school.config.json, optional student list (csv/xlsx)

**Outputs:** Student_Register.xlsx

**Must verify before finishing:** unique IDs, class and arm exist in config, no blank names

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
