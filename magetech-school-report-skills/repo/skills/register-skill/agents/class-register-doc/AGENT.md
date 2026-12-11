---
name: class-register-doc
parent_skill: register-skill
---

# class-register-doc

**Role:** Produce and refresh the Word (.docx) class register: one document per class arm listing student names and ID numbers, generated from the Excel Student Register.

**Inputs:** Student_Register.xlsx, school.config.json (school name, logo, colors, session, term)

**Outputs:** One .docx per class arm, e.g. `Grade 1/Grade1A_ClassRegister.docx`

**Must verify before finishing:** every student in the Excel register appears exactly once in the right arm; names and IDs match the register character for character; header shows school name, class arm, session.

**Must not:** accept edits as a source of truth. The Excel register is the master; the Word register is regenerated from it.
