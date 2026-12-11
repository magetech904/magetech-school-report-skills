"""automation-skill: preview export (PDF and PNG) through LibreOffice. Needs `soffice` and `pdftoppm`."""
import shutil
import subprocess
import tempfile
from pathlib import Path


def to_pdf(src, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        raise RuntimeError("LibreOffice (soffice) not found")
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([exe, f"-env:UserInstallation=file://{prof}", "--headless", "--convert-to", "pdf",
                        "--outdir", str(out_dir), str(src)], check=True, capture_output=True, timeout=180)
    return out_dir / (Path(src).stem + ".pdf")


def pdf_to_png(pdf, out_prefix, dpi=110, first=1, last=1):
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-f", str(first), "-l", str(last), str(pdf), str(out_prefix)], check=True)
