"""Optional MCP server. Requires: pip install -e .[mcp]
Status: not yet exercised against a live MCP client."""
from mcp.server.fastmcp import FastMCP

from magetech_report import config, scaffold, terms

mcp = FastMCP("magetech-school-report")


@mcp.tool()
def term_components(term: int) -> list:
    """Score components and max marks for a term (1, 2 or 3)."""
    return [{"label": c.label, "max": c.max_marks} for c in terms.components(term)]


@mcp.tool()
def validate_config(path: str) -> list:
    """Validate a school.config.json. Returns a list of problems (empty if valid)."""
    return config.validate(config.load(path))


@mcp.tool()
def automation_scaffold_folders(path: str, out_dir: str = "output") -> list:
    """Create class folders and return planned arm workbook paths."""
    return [str(p) for p in scaffold.create_folders(config.load(path), out_dir)]


if __name__ == "__main__":
    mcp.run()
