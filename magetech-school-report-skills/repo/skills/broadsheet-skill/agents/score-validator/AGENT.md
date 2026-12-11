---
name: score-validator
parent_skill: broadsheet-skill
---

# score-validator

**Role:** Add input validation and protection to score cells.

**Inputs:** broadsheet workbook

**Outputs:** workbook with data validation and locked formula cells

**Must verify before finishing:** scores cannot exceed component max; Total cells are locked

**Must not:** invent school data, hardcode names/IDs, overwrite user-entered scores.
