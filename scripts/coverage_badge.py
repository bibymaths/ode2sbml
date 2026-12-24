"""Render a coverage badge SVG from a coverage.xml report.

Usage: python scripts/coverage_badge.py coverage.xml coverage.svg
"""

import sys
import xml.etree.ElementTree as ET


def main(src: str, dst: str) -> None:
    pct = round(float(ET.parse(src).getroot().attrib["line-rate"]) * 100, 1)
    color = "#4c1" if pct >= 90 else "#dfb317" if pct >= 70 else "#e05d44"
    lw, vw = 70, 56
    total = lw + vw
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20">
  <linearGradient id="s" x2="0" y2="100%">
    <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>
    <stop offset="1" stop-opacity=".1"/>
  </linearGradient>
  <rect rx="3" width="{total}" height="20" fill="#555"/>
  <rect rx="3" x="{lw}" width="{vw}" height="20" fill="{color}"/>
  <rect x="{lw}" width="4" height="20" fill="{color}"/>
  <rect rx="3" width="{total}" height="20" fill="url(#s)"/>
  <g fill="#fff" text-anchor="middle" font-family="DejaVu Sans,Verdana,Geneva,sans-serif" font-size="11">
    <text x="{lw // 2}" y="15" fill="#010101" fill-opacity=".3">coverage</text>
    <text x="{lw // 2}" y="14">coverage</text>
    <text x="{lw + vw // 2}" y="15" fill="#010101" fill-opacity=".3">{pct}%</text>
    <text x="{lw + vw // 2}" y="14">{pct}%</text>
  </g>
</svg>
"""
    with open(dst, "w") as f:
        f.write(svg)
    print(f"Coverage: {pct}%")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
