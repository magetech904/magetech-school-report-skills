---
name: register-sync
parent_skill: register-skill
---

# register-sync

**Role:** Detect register changes and list what must update downstream.

**Inputs:** the pupil register (`Student Register - <School> - <Session>.xlsx`), previous snapshot

**Outputs:** change set (added, removed, moved, renamed), passed to broadsheet sync and class-register-doc

**Must verify before finishing:** no student's scores are lost on a move or rename

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
