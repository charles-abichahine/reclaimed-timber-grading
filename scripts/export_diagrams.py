"""Export diagrams/methods_design.mmd, the methods diagram, as diagrams/methods_design.png (one row + legend).

Every box has an icon (diagrams/icons/, ICON:<name> or ICON:<a>+<b> in the .mmd).

Run:  python -I -X utf8 scripts/export_diagrams.py      (from the repo root; needs Node.js)
Uses Mermaid CLI (pinned below) through npx, with the Chrome or Edge already installed, so no browser
is downloaded. Set CHROME=<path to chrome.exe> if yours is somewhere else.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
DIAGRAMS = ROOT / "diagrams"
MMDC = "@mermaid-js/mermaid-cli@11.17.0"
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]
ICON_H = 30                           # px, height of an icon in a box
# Legend drawn under the diagram: (shape, fill, stroke, dashed, label), colours as in methods_design.mmd
LEGEND = [
    ("rect", "#eaf3de", "#c0dd97", False, "data (Huber et al. 2026)"),
    ("rect", "#faeeda", "#fac775", False, "processed (this thesis)"),
    ("rect", "#f7f7f7", "#e7e7e7", False, "experiments (this thesis)"),
    ("rect", "#ffffff", "#595959", False, "process"),
    ("para", "#ffffff", "#595959", False, "data"),
    ("para", "#eaf9ef", "#2dc75c", False, "the target: stiffness measured by the bending test"),
]


def browser():
    for p in [os.environ.get("CHROME")] + BROWSERS:
        if p and Path(p).exists():
            return p
    raise SystemExit("No Chrome or Edge found: set CHROME=<path>")


def with_icons(src, tmp):
    """Replace every ICON:a+b in a .mmd by diagrams/icons/a.svg, b.svg side by side, as one inline image."""
    def img(m):
        names = m.group(1).split("+")
        inner = "".join(f'<svg x="{64 * i}" y="0" width="64" height="40">'
                        + re.sub(r"^<svg[^>]*>|</svg>$", "", (DIAGRAMS / "icons" / f"{n}.svg").read_text().strip())
                        + "</svg>" for i, n in enumerate(names))
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {64 * len(names)} 40">{inner}</svg>'
        data = base64.b64encode(svg.encode()).decode()
        return f"<img src='data:image/svg+xml;base64,{data}' height='{ICON_H}' width='{ICON_H * 64 * len(names) // 40}'/>"
    out = Path(tmp) / src.name
    out.write_text(re.sub(r"ICON:([a-z0-9+]+)", img, src.read_text(encoding="utf-8")), encoding="utf-8")
    return out


def render(src, out, width, pup, extra=()):
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("npx not found: install Node.js")
    subprocess.run([npx, "-y", MMDC, "-i", str(src), "-o", str(out), "-b", "white", "-w", width,
                    "-c", str(DIAGRAMS / "mermaid.config.json"), "-p", str(pup), *extra],
                   check=True, env={**os.environ, "PUPPETEER_SKIP_DOWNLOAD": "true"})
    print("  wrote", out.relative_to(ROOT))


def add_legend(png, items=LEGEND, height=110, font=17):
    """Draw the legend items as one strip under the image (same width), at the scale of the diagram text."""
    a = mpimg.imread(png)[..., :3]
    w = a.shape[1]
    fig = plt.figure(figsize=(w / 100, height / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, height)
    ax.axis("off")
    r = fig.canvas.get_renderer()
    x, y, bw, bh = 60, height / 2, 64, 32
    for shape, fill, stroke, dashed, label in items:
        ls = (0, (4, 3)) if dashed else "-"
        if shape == "rect":
            ax.add_patch(Rectangle((x, y - bh / 2), bw, bh, fc=fill, ec=stroke, lw=2, ls=ls))
        elif shape == "para":
            ax.add_patch(Polygon([(x + 10, y + bh / 2), (x + bw, y + bh / 2), (x + bw - 10, y - bh / 2),
                                  (x, y - bh / 2)], fc=fill, ec=stroke, lw=2))
        elif shape == "line":
            ax.plot([x + bw / 2, x + bw / 2], [y - bh / 2, y + bh / 2], color=stroke, lw=3)
        else:
            ax.annotate("", (x + bw, y), (x, y), arrowprops=dict(arrowstyle="-|>", color=stroke, lw=2, ls=":"))
        t = ax.text(x + bw + 14, y, label, va="center", fontsize=font, family="Arial", color="#434339")
        x = t.get_window_extent(renderer=r).x1 + 55
    fig.canvas.draw()
    strip = np.asarray(fig.canvas.buffer_rgba())[..., :3] / 255.0
    plt.close(fig)
    mpimg.imsave(png, np.vstack([a, np.ones((20, w, 3)), strip]))
    print("  legend under", png.relative_to(ROOT), "" if x < w else f"(too wide: {int(x)} > {w} px)")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        pup = Path(tmp) / "puppeteer.json"
        pup.write_text(json.dumps({"executablePath": browser()}), encoding="utf-8")
        out = DIAGRAMS / "methods_design.png"
        render(with_icons(DIAGRAMS / "methods_design.mmd", tmp), out, "2400", pup, ["-s", "3"])
        add_legend(out)


if __name__ == "__main__":
    main()
