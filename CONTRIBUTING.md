# Contributing

Thanks for helping schools get better report cards.

## Setup
```bash
git clone https://github.com/magetech904/magetech-school-report-skills.git
cd magetech-school-report-skills
pip install -e .
PYTHONPATH=src python -m unittest discover -s tests
```

## Ground rules
- **Never commit real pupil data** (names, IDs, scores, fees). Use fictional data only.
- Do not hardcode any school detail. Everything comes from `school.config.json`.
- Excel output uses formulas, not pasted values, and must recalculate with zero errors.
- Report layout changes must keep the centered header and one-page A4 print.
- Add or update a test for every behavior change.

## Adding a skill or agent
1. Create `skills/<name>/SKILL.md` and `manifest.json`.
2. Add `agents/<agent>/AGENT.md` for each agent (role, inputs, outputs, checks, must-not list).
3. Register it in `skills.json`.

## Pull requests
Describe what changed and why, attach a screenshot for any layout change, and confirm tests pass.
