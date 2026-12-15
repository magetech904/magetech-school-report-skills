---
name: register-builder
parent_skill: register-skill
---

# register-builder

**Role:** Create the pupil register (`Student Register - <School> - <Session>.xlsx`) with a validated table (S/N, Student ID, Student Name, Class, Arm, Date Added).

**Inputs:** school.config.json, optional student list (csv/xlsx, the Excel template, or the app's upload)

**Outputs:** the pupil register and the Excel upload template (`Pupil List Template - <School> - <Session>.xlsx`)

**Must verify before finishing:** unique IDs, class and arm exist in config, no blank names

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
