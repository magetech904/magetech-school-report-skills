---
name: sync-orchestrator
parent_skill: automation-skill
---

# sync-orchestrator

**Role:** Run register-sync then update broadsheets and reports.

**Inputs:** register change set

**Outputs:** updated workbooks plus change log

**Must verify before finishing:** scores preserved, report selector lists new students

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
