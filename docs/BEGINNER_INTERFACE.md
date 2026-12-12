# Beginner interface: how the guided setup should talk

Goal: a school owner who has never seen a terminal can set everything up by answering plain questions. This is the script every interface (AI agent chat, web wizard) follows. It mirrors `magetech_report/intake.py`.

## Rules for any interface
- One question per screen. Plain words. Show an example under every question.
- Use buttons for choices. Never ask the user to edit a config file.
- Never guess. If an answer is missing, keep asking.
- Pupils are **optional** at setup. Say so: "You can add pupils later."
- Excel is the working format. PDF is only offered at the end, under "Print".

## The questions, in order
1. School name
2. Logo (upload)
3. Motto
4. School colors (offer "take colors from my logo")
5. Address
6. Phone numbers
7. Session (e.g. 2026/2027)
8. Term: 1st, 2nd or 3rd
9. **Scoring style** (buttons):
   - "One CA over 40 + Exam 60 = 100"
   - "Two CAs (20 + 20) + Exam 60 = 100"
   - "Follow the term (1st term one CA, 2nd and 3rd term two CAs)"
10. Classes (e.g. Prep 1, Grade 1)
11. Arms per class (e.g. A, B, C)
12. Subjects per class (paste a list or type them)
13. Grading scale (offer a standard scale to edit)
14. Report card design reference (upload a photo, optional)
15. Pupils: "Do you have your pupil list ready?" Yes: upload Excel/CSV. Not yet: skip, add later.

## Finish screen
Show what was created (register, class folders, arm workbooks, Word class registers) with download buttons. Add a clear note: "When you add pupils to the register, press Update and everything refreshes."
