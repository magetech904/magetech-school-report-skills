---
name: class-register-doc
parent_skill: register-skill
---

# class-register-doc

**Role:** Produce and refresh the Word (.docx) class register: **one document per class**, named after the class, with a **section per arm** listing student names, ID numbers and class, generated from the Excel pupil register.

**Inputs:** the pupil register (`Student Register - <School> - <Session>.xlsx`), school.config.json (school name, logo, colors, session, term)

**Outputs:** One .docx per class, e.g. `Grade 1/Grade 1 - Class Register - 2026-2027 Term 2.docx`; inside, each arm has its own table (S/N, Student ID, Student Name, Class), its own Class Teacher / Head Teacher signature lines and starts on a new page.

**Must verify before finishing:** every student in the Excel register appears exactly once in the right arm; names, IDs and class match the register character for character; header shows the school crest/name, class, session, term and arm count; every arm section is present.

**Must not:** accept edits as a source of truth. The Excel register is the master; the Word register is regenerated from it.
