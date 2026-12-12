"""Suggest two brand colours from a logo image (best effort; the user can always change them)."""
import colorsys


def suggest(path):
    from PIL import Image

    im = Image.open(path).convert("RGB")
    im.thumbnail((120, 120))
    counts = {}
    for px in im.getdata():
        r, g, b = px
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.30 or v < 0.15 or v > 0.95:      # skip whites, greys, near-blacks
            continue
        key = (r // 24, g // 24, b // 24)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return {"primary": "#1F3A5F", "secondary": "#C9A227"}
    ranked = sorted(counts, key=counts.get, reverse=True)[:12]
    cols = [tuple(min(255, k * 24 + 12) for k in key) for key in ranked]

    def lum(c):
        return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]

    def dist(a, b):
        return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5

    primary = min(cols[:6], key=lum)
    others = [c for c in cols if dist(c, primary) > 90] or cols
    secondary = max(others[:6], key=lambda c: colorsys.rgb_to_hsv(*(x / 255 for x in c))[1])
    hx = lambda c: "#{:02X}{:02X}{:02X}".format(*c)
    return {"primary": hx(primary), "secondary": hx(secondary)}
