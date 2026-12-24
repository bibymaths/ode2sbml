#!/usr/bin/env python3
"""Generate the ode2sbml marks in docs/assets/brand/. Needs only the standard library.

The frame is the one shared by the author's projects: a navy rounded square with two copper angle brackets, which here
also read as the brackets of an XML tag. The glyph is what ode2sbml converts: an ODE system, drawn as two trajectories,
a substrate decaying (teal) and a product rising (blue), with their initial and final values (amber) and the point where
they meet (red). The letters are monoline strokes drawn here (no font outlines); the subtitle is SVG text in the viewer's
sans-serif font. All shapes are original work of this project (MIT, as the code).

Usage:
    python3 scripts/build_brand.py [--no-rasters]
Rasters (PNG, ICO) are made from the SVGs with Inkscape when it is on PATH.
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "assets" / "brand"
NAVY, NAVY_DARK, COPPER = "#1f2a44", "#141c30", "#c4692f"
TEAL, BLUE, AMBER, RED = "#2ec4b6", "#3a8fd6", "#ffbf69", "#e71d36"
NAME = "ode2sbml"
SUBTITLE = "Python ODE models to SBML Level 3 Version 2 and PEtab"
FONT = "'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"

# Decay and rise share their x control points and mirror each other about y = 256, so they meet on that line.
X = (104, 196, 268, 408)
DECAY_Y = (176, 280, 336, 336)
RISE_Y = tuple(512 - y for y in DECAY_Y)


def _bezier(p, t):
    a, b, c, d = p
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t**2 * c + t**3 * d


def _meet():
    """Where the two curves cross: the parameter at which the decay curve reaches y = 256 (bisection)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _bezier(DECAY_Y, mid) < 256 else (lo, mid)
    return round(_bezier(X, lo), 1), 256


def _curve(ys, scale=1.0, dx=0.0, dy=0.0):
    pts = [(x * scale + dx, y * scale + dy) for x, y in zip(X, ys, strict=True)]
    (a, b, c, d) = [f"{x:g} {y:g}" for x, y in pts]
    return f"M{a}C{b} {c} {d}"


def brackets(left, right, top, bottom, depth, width):
    """The two copper angle brackets of the shared frame."""
    mid = (top + bottom) / 2
    d = (f"M{left + depth} {top}L{left} {mid:g}L{left + depth} {bottom}"
         f"M{right - depth} {top}L{right} {mid:g}L{right - depth} {bottom}")
    return (f'<path d="{d}" fill="none" stroke="{COPPER}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def mark():
    """The full mark on a 512 x 512 canvas."""
    def line(d, color):  # a navy casing under the colour separates the curves where they cross
        return (f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="42" stroke-linecap="round"/>'
                f'<path d="{d}" fill="none" stroke="{color}" stroke-width="22" stroke-linecap="round"/>')
    ends = [(X[0], DECAY_Y[0]), (X[0], RISE_Y[0]), (X[3], DECAY_Y[3]), (X[3], RISE_Y[3])]
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="21" fill="{AMBER}" stroke="{NAVY}" stroke-width="8"/>' for x, y in ends)
    mx, my = _meet()
    meet = f'<circle cx="{mx:g}" cy="{my}" r="21" fill="{RED}" stroke="{NAVY}" stroke-width="8"/>'
    return (f'<rect width="512" height="512" rx="104" fill="{NAVY}"/>{brackets(38, 474, 168, 344, 30, 18)}'
            f"{line(_curve(RISE_Y), BLUE)}{line(_curve(DECAY_Y), TEAL)}{dots}{meet}")


def favicon():
    """Simplified for 16 px: frame, the two curves, the meeting point."""
    s = 64 / 512
    mx, my = _meet()
    return (f'<rect width="64" height="64" rx="14" fill="{NAVY}"/>{brackets(5, 59, 21, 43, 4, 3.5)}'
            f'<path d="{_curve(RISE_Y, s)}" fill="none" stroke="{BLUE}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="{_curve(DECAY_Y, s)}" fill="none" stroke="{TEAL}" stroke-width="5" stroke-linecap="round"/>'
            f'<circle cx="{mx * s:.1f}" cy="{my * s:g}" r="5.5" fill="{RED}" stroke="{NAVY}" stroke-width="1.5"/>')


# Monoline glyphs, x-height from y = 58 to the baseline y = 112, ascenders from y = 30:
# (path at pen position x, advance width).
GLYPHS = {
    "o": (lambda x: f"M{x + 6} 85a22 27 0 1 0 44 0a22 27 0 1 0 -44 0", 58),
    "d": (lambda x: f"M{x + 48} 30V112M{x + 48} 85a21 27 0 1 0 -42 0a21 27 0 1 0 42 0", 60),
    "e": (lambda x: f"M{x + 6} 86H{x + 50}q0 -28 -22 -28q-24 0 -24 27q0 27 26 27q14 0 20 -8", 58),
    "2": (lambda x: f"M{x + 6} 60Q{x + 6} 40 {x + 26} 40Q{x + 46} 40 {x + 46} 60Q{x + 46} 74 {x + 30} 88"
                    f"L{x + 6} 112H{x + 48}", 58),
    "s": (lambda x: f"M{x + 42} 66Q{x + 36} 58 {x + 23} 58Q{x + 6} 58 {x + 6} 71Q{x + 6} 83 {x + 23} 85"
                    f"Q{x + 42} 87 {x + 42} 99Q{x + 42} 112 {x + 23} 112Q{x + 9} 112 {x + 4} 104", 52),
    "b": (lambda x: f"M{x + 6} 30V112M{x + 6} 85a22 27 0 1 1 44 0a22 27 0 1 1 -44 0", 60),
    "m": (lambda x: f"M{x + 6} 58V112M{x + 6} 78q0 -20 18 -20q18 0 18 20V112M{x + 42} 78q0 -20 18 -20q18 0 18 20V112", 86),
    "l": (lambda x: f"M{x + 8} 30V100q0 12 12 12", 30),
}


def letters(text, x, color, width=15):
    """``text`` as stroked glyphs starting at ``x``; returns (svg, advance width)."""
    parts, pen = [], x
    for ch in text:
        draw, advance = GLYPHS[ch]
        parts.append(draw(pen))
        pen += advance
    return (f'<path d="{"".join(parts)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-linejoin="round"/>'), pen - x


def svg(w, h, body, label):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>\n'


def lettering(x, ink, accent, sub):
    """Name ("ode", a copper "2", "sbml") and subtitle; returns (svg, right edge)."""
    a, wa = letters("ode", x, ink)
    b, wb = letters("2", x + wa + 4, COPPER)
    c, wc = letters("sbml", x + wa + wb + 8, accent)
    text = (f'<text x="{x + 2}" y="182" font-family="{FONT}" font-size="30" font-weight="600" '
            f'fill="{sub}">{SUBTITLE}</text>')
    return a + b + c + text, x + wa + wb + 8 + wc


def wordmark(ink, accent, sub):
    body, right = lettering(196, ink, accent, sub)
    return svg(max(round(right + 12), 196 + 930), 192,
               f'<g transform="translate(0 6) scale({168 / 512})">{mark()}</g>{body}', f"{NAME}: {SUBTITLE}")


def social():
    """The 1280 x 640 GitHub card: mark above the lettering."""
    body, _ = lettering(0, "#f4f6fb", TEAL, "#e8935c")
    width = 830  # the subtitle is the widest line
    return svg(1280, 640,
               f'<rect width="1280" height="640" fill="{NAVY_DARK}"/>'
               f'<g transform="translate(500 70) scale({280 / 512})">{mark()}</g>'
               f'<g transform="translate({(1280 - width) / 2:.1f} 370)">{body}</g>', f"{NAME}: {SUBTITLE}")


def svgs():
    return {"logo.svg": svg(512, 512, mark(), NAME).replace("<svg ", '<svg width="512" height="512" ', 1),
            "favicon.svg": svg(64, 64, favicon(), NAME).replace("<svg ", '<svg width="64" height="64" ', 1),
            "wordmark-light.svg": wordmark(NAVY, "#12857b", "#a3531f"),
            "wordmark-dark.svg": wordmark("#f4f6fb", TEAL, "#e8935c")}


def rasters():
    inkscape = shutil.which("inkscape")
    if not inkscape:
        print("inkscape not found: logo-512.png, apple-touch-icon.png, favicon.ico, social-preview.png not written")
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "social.svg").write_text(social())

        def png(src, out, w, h):
            subprocess.run([inkscape, str(src), "-w", str(w), "-h", str(h), "-o", str(out)],
                           check=True, capture_output=True)
        png(OUT / "logo.svg", OUT / "logo-512.png", 512, 512)
        png(OUT / "logo.svg", OUT / "apple-touch-icon.png", 180, 180)
        png(tmp / "social.svg", OUT / "social-preview.png", 1280, 640)
        sizes = (16, 32, 48)
        for s in sizes:
            png(OUT / "favicon.svg", tmp / f"{s}.png", s, s)
        data = [(tmp / f"{s}.png").read_bytes() for s in sizes]
    # ICO container with PNG entries
    head, offset = bytearray(struct.pack("<HHH", 0, 1, len(sizes))), 6 + 16 * len(sizes)
    for s, d in zip(sizes, data, strict=True):
        head += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(d), offset)
        offset += len(d)
    (OUT / "favicon.ico").write_bytes(bytes(head) + b"".join(data))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-rasters", action="store_true", help="write only the SVGs")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in svgs().items():
        (OUT / name).write_text(text)
    if not args.no_rasters:
        rasters()
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())))


if __name__ == "__main__":
    main()
