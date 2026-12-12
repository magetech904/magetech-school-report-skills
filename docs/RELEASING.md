# Releasing

1. Update `version` in `pyproject.toml` and `src/magetech_report/__init__.py`, and `skills.json`.
2. Add the entry to `CHANGELOG.md`.
3. Run `PYTHONPATH=src python -m unittest discover -s tests`.
4. `git add -A && git commit -m "Release vX.Y.Z" && git tag vX.Y.Z && git push && git push --tags`.
5. On GitHub: Releases > Draft a new release > choose the tag > paste the changelog entry.
