"""Logo handling: turn whatever picture a school uploads into one safe RGB PNG.

Print-design programs often hand out CMYK JPEGs; phones produce EXIF-rotated or
huge photos; browsers share WebP and designers use TIFF/BMP. Word and Excel
cannot read all of those, and a failed image used to block the whole build. So
every upload is normalised here to a plain RGB PNG that both engines read.

A logo must never block report generation: generation code calls
:func:`resolve` and embeds the picture inside ``try/except``.
"""
import io
import logging
import os
import time
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

log = logging.getLogger("magetech_report.logo")

MAX_BYTES = 10 * 1024 * 1024
MAX_SIDE = 1200
NAME = "logo.png"

MESSAGE_NOT_PICTURE = ("That file could not be used as a picture. Please choose a PNG, JPG, "
                       "WebP or GIF picture.")
MESSAGE_TOO_BIG = "That picture is bigger than 10 MB. Please choose a smaller picture."
MESSAGE_TOO_LARGE = "That picture is too large to process. Please choose a smaller picture."
MESSAGE_SAVE_FAILED = ("The logo could not be saved. Check that the app's folder can be written "
                       "to, then try again.")

try:  # Pillow 9.1+ keeps the alias but emits a deprecation warning
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:  # pragma: no cover - old Pillow
    RESAMPLE = Image.LANCZOS


class LogoError(ValueError):
    """A friendly, user-facing sentence about a logo problem."""


def _as_rgb(im):
    """Return a plain RGB image: transparency flattened onto white, odd modes converted."""
    if im.mode in ("I", "I;16", "I;16B", "I;16L", "F"):
        im = im.convert("L")
    if im.mode == "P":
        im = im.convert("RGBA")
    if im.mode in ("RGBA", "LA", "PA"):
        rgba = im.convert("RGBA")
        flat = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        flat.alpha_composite(rgba)
        return flat.convert("RGB")
    return im.convert("RGB")


def ingest(data: bytes, assets_dir) -> dict:
    """Normalise picture bytes to ``<assets_dir>/logo.png``.

    Accepts anything Pillow can decode (PNG/JPEG/WEBP/BMP/GIF/TIFF). Raises
    :class:`LogoError` with a sentence a school can understand. Returns
    ``{"path": "assets/logo.png", "width": W, "height": H}``.
    """
    assets = Path(assets_dir)
    if not data:
        raise LogoError(MESSAGE_NOT_PICTURE)
    if len(data) > MAX_BYTES:
        raise LogoError(MESSAGE_TOO_BIG)
    try:
        assets.mkdir(parents=True, exist_ok=True)
    except OSError:
        log.exception("Could not create the assets folder")
        raise LogoError(MESSAGE_SAVE_FAILED)
    try:
        with Image.open(io.BytesIO(data)) as opened:
            opened.load()
            image = ImageOps.exif_transpose(opened)
            image = _as_rgb(image)
            image.thumbnail((MAX_SIDE, MAX_SIDE), RESAMPLE)
            width, height = image.size
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            png = buffer.getvalue()
    except (UnidentifiedImageError, SyntaxError, ValueError, OSError) as exc:
        if isinstance(exc, OSError) and exc.errno in (28, 13):
            log.exception("Could not read the uploaded picture")
            raise LogoError(MESSAGE_SAVE_FAILED)
        log.warning("The uploaded logo could not be decoded: %s", exc)
        raise LogoError(MESSAGE_NOT_PICTURE)
    except Image.DecompressionBombError:
        raise LogoError(MESSAGE_TOO_LARGE)
    except MemoryError:
        raise LogoError(MESSAGE_TOO_LARGE)
    except Exception:  # defensive: an exotic mode must not produce a 500
        log.exception("The uploaded logo could not be normalised")
        raise LogoError(MESSAGE_NOT_PICTURE)

    target = assets / NAME
    temporary = assets / (".incoming-" + uuid.uuid4().hex[:10] + ".png")
    try:
        temporary.write_bytes(png)
    except OSError:
        log.exception("Could not write the normalised logo")
        try:
            if temporary.exists():
                temporary.unlink()
        except OSError:
            pass
        raise LogoError(MESSAGE_SAVE_FAILED)
    saved = False
    last_exc = None
    for attempt in range(5):
        try:
            os.replace(temporary, target)
            saved = True
            break
        except PermissionError as exc:
            # A preview, antivirus scan or file indexer may briefly hold logo.png.
            last_exc = exc
            time.sleep(0.12 * (attempt + 1))
            if attempt == 2:
                try:
                    with open(target, "wb") as fh:
                        fh.write(png)
                    saved = True
                    break
                except OSError as exc2:
                    last_exc = exc2
        except OSError as exc:
            last_exc = exc
            break
    try:
        if temporary.exists():
            temporary.unlink()
    except OSError:
        pass
    if not saved:
        log.warning("Could not save the normalised logo: %s", last_exc)
        raise LogoError(MESSAGE_SAVE_FAILED)

    # Remove every other logo.* so a saved config can never point at a stale file.
    for old in assets.glob("logo.*"):
        if old.name != NAME:
            try:
                old.unlink()
            except OSError:
                log.warning("An old logo file could not be removed: %s", old.name)
    return {"path": f"assets/{NAME}", "width": width, "height": height}


def resolve(base, cfg) -> Path | None:
    """Find the logo file that should be embedded.

    Prefers ``cfg["school"]["logo_path"]`` when that file exists, then any
    ``assets/logo.*`` file (which fixes configs whose path went stale after a
    re-upload). Returns ``None`` when the school has no logo.
    """
    base = Path(base or ".")
    school = (cfg or {}).get("school") if isinstance(cfg, dict) else None
    school = school if isinstance(school, dict) else {}
    configured = str(school.get("logo_path") or "").strip()
    if configured:
        candidate = Path(configured)
        if not candidate.is_absolute():
            candidate = base / candidate
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            pass
    assets = base / "assets"
    try:
        candidates = sorted(p for p in assets.glob("logo.*") if p.is_file())
    except OSError:
        return None
    for path in candidates:
        if path.name == NAME:
            return path
    return candidates[0] if candidates else None


def relative(path, base) -> str:
    """A workspace-relative, forward-slash path for a logo file (config friendly)."""
    try:
        return str(Path(path).resolve().relative_to(Path(base).resolve())).replace("\\", "/")
    except (ValueError, OSError):
        return str(path)


def refresh(cfg, base):
    """Point ``cfg["school"]["logo_path"]`` at the logo file that actually exists.

    Returns the resolved path (or ``None``). Removes a stale path when no logo
    file is left, so the workbook never refers to a missing picture.
    """
    base = Path(base or ".")
    found = resolve(base, cfg)
    if isinstance(cfg, dict):
        school = cfg.get("school")
        if not isinstance(school, dict):
            school = cfg["school"] = {}
        if found is None:
            school.pop("logo_path", None)
        else:
            school["logo_path"] = relative(found, base)
    return found


def remove(assets_dir) -> int:
    """Delete every ``logo.*`` file. Returns how many files were removed."""
    assets = Path(assets_dir)
    removed = 0
    try:
        paths = sorted(assets.glob("logo.*"))
    except OSError:
        return 0
    for path in paths:
        try:
            if path.is_file():
                path.unlink()
                removed += 1
        except OSError:
            log.warning("A logo file could not be removed: %s", path.name)
    return removed
