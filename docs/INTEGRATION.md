# Integration

## Any agent
Load `skills.json`, pick a skill, read its `SKILL.md` and `manifest.json`. Each manifest lists inputs, outputs and the CLI command that runs it.

## MCP
`mcp/server.py` exposes the skills as MCP tools (optional, `pip install -e .[mcp]`). Tool names match manifest ids, e.g. `automation_scaffold_folders`.
Status: written against the official Python SDK, not yet exercised against a live client.

## CLI
`magetech-report validate|scaffold|term-info`
