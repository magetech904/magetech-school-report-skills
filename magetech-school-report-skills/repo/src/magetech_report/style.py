"""Shared styling helpers."""
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FONT = "Arial"


def rgb(h):
    return h.lstrip("#").upper()


def tint(h, f):
    """Mix a hex colour with white. f=0 -> original, f=1 -> white."""
    h = rgb(h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = lambda c: int(c + (255 - c) * f)
    return f"{m(r):02X}{m(g):02X}{m(b):02X}"


def fill(h):
    return PatternFill("solid", start_color=rgb(h), end_color=rgb(h))


def font(size=10, bold=False, color="222222", italic=False):
    return Font(name=FONT, size=size, bold=bold, color=rgb(color), italic=italic)


def side(color="BFBFBF", style="thin"):
    return Side(style=style, color=rgb(color))


def box(color="BFBFBF", style="thin"):
    s = side(color, style)
    return Border(left=s, right=s, top=s, bottom=s)


def center(wrap=True, h="center"):
    return Alignment(horizontal=h, vertical="center", wrap_text=wrap)


def left(wrap=True, indent=0):
    return Alignment(horizontal="left", vertical="center", wrap_text=wrap, indent=indent)
