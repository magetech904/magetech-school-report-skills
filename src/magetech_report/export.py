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


def print_pdf(workbook, out_dir, sheets=("Report", "Broadsheet"), pupil_id=None, out_name=None):
    """PDF for printing only. Excel stays the working format.

    Hides every sheet not listed, optionally selects one pupil on the report card, and converts
    with LibreOffice. ``out_name`` sets the PDF file name (with or without ``.pdf``); when it is
    omitted the old ``<workbook>_print.pdf`` / ``<workbook>_<pupil>.pdf`` naming is kept."""
    from openpyxl import load_workbook

    wb = load_workbook(workbook)
    want = {s.lower() for s in sheets}
    first_visible = None
    for i, ws in enumerate(wb.worksheets):
        if ws.title.lower() in want:
            first_visible = i if first_visible is None else first_visible
        else:
            ws.sheet_state = "hidden"
    if first_visible is None:
        raise ValueError(f"None of the sheets {sheets} exist in {workbook}")
    wb.active = first_visible
    if pupil_id:
        wb["Report"]["H8"] = pupil_id
    if out_name:
        stem = Path(str(out_name)).stem
    else:
        stem = Path(workbook).stem + (f"_{pupil_id}" if pupil_id else "_print")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_xlsx = Path(tmp) / (stem + ".xlsx")
        wb.save(tmp_xlsx)
        return to_pdf(tmp_xlsx, out_dir)
