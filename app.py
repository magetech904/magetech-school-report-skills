"""Vercel entry point for Magetech School Reports.

Vercel's Python runtime loads the ASGI ``app`` below. The workspace (school config, logo,
pupils, Excel/Word files, PDFs and the access password file) is kept in a **private Vercel
Blob** store and mirrored to a temporary folder around each request (see web/cloud.py).
Set the access password in the Vercel project as MAGETECH_WEB_PASSWORD before going live.
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from magetech_report.web.cloud import create_vercel_app  # noqa: E402

app = create_vercel_app()

# ``create_vercel_app`` returns the FastAPI app with the Blob workspace middleware wrapped around
# it; Vercel's Python runtime can serve any ASGI callable, and FastAPI's app is one.
