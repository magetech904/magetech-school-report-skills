"""Vercel entry point for Magetech School Reports (multi-school portal).

Vercel's Python runtime loads the ASGI ``app`` below. The home page lets a school create its own
workspace (self-signup, own password) and each school lives at ``/s/<school-code>/``. Every
school's files are kept in a **private Vercel Blob** store and mirrored to a temporary folder
around each request (see web/portal.py and web/cloud.py). An older single-school deployment is
moved to its own ``/s/<code>/`` address automatically on first use.
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from magetech_report.web.portal import create_portal_app  # noqa: E402

app = create_portal_app()
