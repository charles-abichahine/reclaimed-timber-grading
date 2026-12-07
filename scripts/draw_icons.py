"""Draw the icons of the methods diagram as small technical drawings (6 Nov, Charles chose style B).

One ink, thin lines, the batten always drawn the same way: a hatched section in elevation. Only the tool
around it changes. Colour stays in the diagram itself (ready, processed, data shape), not in the icons.

Run:  python -I -X utf8 scripts/draw_icons.py      (from the repo root)
Writes diagrams/icons/<name>.svg (64 × 40). export_diagrams.py puts them into the boxes (ICON:<name>).
"""
from pathlib import Path

ICONS = Path(__file__).resolve().parent.parent / "diagrams" / "icons"
INK = "#2b2b2b"
SOFT = "#6b6b6b"
HATCH = ('<defs><pattern id="h" width="3.2" height="3.2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<line x1="0" y1="0" x2="0" y2="3.2" stroke="{SOFT}" stroke-width="0.7"/></pattern></defs>')


def batten(x, y, w, h=6):
    """The batten in elevation: a hatched strip with an ink outline."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#h)" stroke="{INK}" stroke-width="0.9"/>'


def arrow_down(x, y0, y1):
    return f'<path d="M{x} {y0} V{y1} M{x - 2.5} {y1 - 3} L{x} {y1} L{x + 2.5} {y1 - 3}"/>'


def label(x, y, text, size=6.5):
    return (f'<text x="{x}" y="{y}" font-family="Arial, Helvetica, sans-serif" font-size="{size}" '
            f'text-anchor="middle" fill="{SOFT}" stroke="none">{text}</text>')


BODY = {
    # 4-point bending: batten on two supports, two loads, ground line
    "bend": batten(4, 17, 56) + '<path d="M10 23 l-4 7 h8 z M54 23 l-4 7 h8 z M2 30 h60"/>'
            + arrow_down(23, 3, 15) + arrow_down(41, 3, 15),
    # longitudinal vibration: grader at the end, standing wave above, f0
    "vib": f'<rect x="2" y="13" width="9" height="13" fill="none"/><path d="M4 17 h5"/>' + batten(12, 17, 50)
           + f'<path d="M12 10 q6.25 -7 12.5 0 t12.5 0 t12.5 0 t12.5 0" stroke="{SOFT}"/>' + label(37, 36, "f₀"),
    # moisture: a drop over the section, percent
    "drop": '<path d="M32 4 C27 12 23 17 23 22 a9 9 0 0 0 18 0 C41 17 37 12 32 4 z"/>' + label(32, 25, "ω %", 6),
    # weighing: batten on a scale, kg
    "scale": batten(6, 9, 52) + '<path d="M16 15 v4 M48 15 v4 M10 19 h44 v13 h-44 z"/>' + label(32, 29, "kg"),
    # CT: gantry ring around the cross-section, dashed rays
    "ct": '<circle cx="32" cy="20" r="17"/><circle cx="32" cy="20" r="13" stroke-dasharray="1.2 1.6"/>'
          + '<rect x="25" y="15" width="14" height="10" fill="url(#h)" stroke="#2b2b2b" stroke-width="0.9"/>',
    # stiffness profile along the piece: axes and a line
    "profile": f'<path d="M6 4 V34 H60"/><path d="M6 10 h2 M6 22 h2" />'
               + '<polyline points="9,22 15,17 21,19 27,11 33,15 39,25 45,18 51,20 58,13"/>' + label(58, 39, "x", 6),
    # zones: batten with three dimension lines (the bending zones)
    "zones": batten(4, 22, 56) + '<path d="M4 15 h18 M22 12 v6 M4 12 v6 M23 9 h18 M41 6 v6 M23 6 v6 M42 15 h18 M60 12 v6 M42 12 v6"/>',
    # photo: camera above the batten face, dashed view cone
    "camera": '<rect x="24" y="3" width="16" height="10" rx="1"/><circle cx="32" cy="8" r="3"/>'
              + f'<path d="M26 13 L10 25 M38 13 L54 25" stroke="{SOFT}" stroke-dasharray="1.5 1.5"/>' + batten(6, 26, 52),
    # knot map: the batten face with knots
    "knots": '<rect x="4" y="12" width="56" height="16"/>'
             + '<ellipse cx="17" cy="18" rx="3" ry="2" fill="#2b2b2b"/><ellipse cx="33" cy="23" rx="4" ry="2.5" fill="#2b2b2b"/>'
             + '<ellipse cx="48" cy="16" rx="2.2" ry="1.6" fill="#2b2b2b"/>'
             + f'<path d="M6 15 q10 2 20 0 t20 0 t12 0 M6 25 q10 -2 20 0 t20 0 t12 0" stroke="{SOFT}" stroke-width="0.6"/>',
    # one row per zone: a table, header hatched
    "rows": '<rect x="10" y="5" width="44" height="7" fill="url(#h)"/><rect x="10" y="5" width="44" height="30"/>'
            + '<path d="M10 12 h44 M10 19.7 h44 M10 27.4 h44 M24 5 v30 M39 5 v30"/>',
    # batch value: a stack of battens with one class stamp
    "batch": batten(6, 26, 44) + batten(6, 18, 44) + batten(6, 10, 44)
             + '<rect x="40" y="3" width="20" height="10" fill="#ffffff"/>' + label(50, 10.5, "C24", 6.5),
    # model: points and a fitted line
    "model": '<path d="M6 4 V34 H60"/>' + "".join(f'<circle cx="{x}" cy="{y}" r="1.6"/>' for x, y in
                                                   [(13, 28), (19, 24), (25, 26), (31, 18), (38, 20), (44, 13), (51, 10)])
             + '<path d="M9 31 L57 7"/>',
    # three tiers: rising bars, two class limits dashed
    "tiers": f'<path d="M4 34 H60"/><path d="M4 24 H60 M4 14 H60" stroke="{SOFT}" stroke-dasharray="2 2"/>'
             + '<rect x="10" y="27" width="11" height="7"/><rect x="27" y="18" width="11" height="16" fill="url(#h)"/>'
             + '<rect x="44" y="8" width="11" height="26"/>',
    # scores: horizontal bars on an axis
    "scores": '<path d="M8 4 V36"/><rect x="8" y="7" width="44" height="6"/><rect x="8" y="17" width="34" height="6" fill="url(#h)"/>'
              + '<rect x="8" y="27" width="20" height="6"/>',
}


def main():
    ICONS.mkdir(parents=True, exist_ok=True)
    for name, body in BODY.items():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 40" width="64" height="40">' + HATCH
               + f'<g fill="none" stroke="{INK}" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round">'
               + body + "</g></svg>")
        (ICONS / f"{name}.svg").write_text(svg, encoding="utf-8")
    print("wrote", len(BODY), "icons to", ICONS)


if __name__ == "__main__":
    main()
