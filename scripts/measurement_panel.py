"""Item 3 · Measurement panel: what each measurement gives, drawn for one piece on the same length axis.

Run:  python -I -X utf8 scripts/measurement_panel.py [piece]      (from the repo root, in the .venv; default piece 27)
Reads csv/zones.csv, csv/profiles_sections.csv, csv/knots_sections.csv, plots/photos/knots_piece<N>.png.
Writes plots/measurements/<N>_*.png, used by 02-proposal/session-05/measurements/measurements.html.

One picture per output, all on the same x axis (position along the piece):
- vibration: one value for the whole piece
- CT: stiffness every 10 mm, and its mean over each of Huber's 3 zones
- photo (approximated from the CT faces): knot share every 10 mm, and its mean over each zone
- bending test: one measured value per zone
Dotted lines = tier limits C14 (7 GPa) and C24 (11 GPa), EN 338 mean E.
"""
import sys
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
OUT = ROOT / "plots" / "measurements"
PANEL = ROOT.parents[1] / "02-proposal" / "session-05" / "measurements" / "img"

C14, C24 = 7.0, 11.0                  # GPa
SIZE = (7.5, 1.7)
GREY, BLUE, ORANGE, GREEN, PURPLE = "#595959", "#378ADD", "#fe9f4d", "#2dc75c", "#8f7fee"


def axis(ax, L, ylabel, tiers=True):
    ax.set_xlim(0, L)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    if tiers:
        for t in (C14, C24):
            ax.axhline(t, ls=":", color=GREY, lw=0.8)
        ax.text(L, C14, " C14", fontsize=7, va="center", color=GREY)
        ax.text(L, C24, " C24", fontsize=7, va="center", color=GREY)


def zone_lines(ax, z, col, color, scale=1.0, lift=0.4):
    for _, r in z.iterrows():
        ax.hlines(r[col] * scale, r.x_start_m, r.x_end_m, color=color, lw=2.5)
        ax.text((r.x_start_m + r.x_end_m) / 2, r[col] * scale + lift, f"zone {r.zone:.0f}", fontsize=7,
                ha="center", va="bottom", color=color)


def save(fig, name, bottom=0.16):
    fig.subplots_adjust(left=0.08, right=0.94, top=0.95, bottom=bottom)   # same frame on every picture, so the x axes line up
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)


def main(pid):
    OUT.mkdir(parents=True, exist_ok=True)
    zones = pd.read_csv(ROOT / "csv" / "zones.csv")
    z = zones[zones.ID == pid]
    ct = pd.read_csv(ROOT / "csv" / "profiles_sections.csv").query("ID == @pid")
    kn = pd.read_csv(ROOT / "csv" / "knots_sections.csv").query("ID == @pid")
    L = max(z.L.iloc[0] / 1000, ct.x_m.max() + 0.01)
    ymax = max(C24, ct.E_edge_GPa.max(), z.E_bending.max() / 1000) + 2

    fig, ax = plt.subplots(figsize=SIZE)
    E = z.E_vibration.iloc[0] / 1000
    ax.hlines(E, 0, L, color=BLUE, lw=2.5)
    ax.text(L / 2, E + 0.4, f"one value for the whole piece: {E:.1f} GPa", fontsize=8, ha="center", va="bottom", color=BLUE)
    axis(ax, L, "E (GPa)")
    ax.set_ylim(0, ymax)
    save(fig, f"{pid}_vibration.png")

    fig, ax = plt.subplots(figsize=SIZE)
    ax.plot(ct.x_m, ct.E_edge_GPa, color=PURPLE, lw=0.8, label="every 10 mm")
    zone_lines(ax, z, "E_CT_edge", PURPLE, 1 / 1000)
    axis(ax, L, "E (GPa)")
    ax.set_ylim(0, ymax)
    save(fig, f"{pid}_ct_profile.png")

    fig, ax = plt.subplots(figsize=SIZE)
    ax.plot(kn.x_m, kn.knot_share * 100, color=ORANGE, lw=0.8)
    zone_lines(ax, z, "knot_share_mean", ORANGE, 100, lift=2)
    axis(ax, L, "knot share (%)", tiers=False)
    ax.set_ylim(0, max(kn.knot_share.max() * 100 + 5, 10))
    save(fig, f"{pid}_knot_profile.png")

    fig, ax = plt.subplots(figsize=SIZE)
    zone_lines(ax, z, "E_bending", GREEN, 1 / 1000)
    axis(ax, L, "E (GPa)")
    ax.set_ylim(0, ymax)
    ax.set_xlabel("position along the piece (m)", fontsize=8)
    save(fig, f"{pid}_bending_zones.png", bottom=0.28)

    # one face of the knot map (top panel of knot_map.py --show)
    faces = ROOT / "plots" / "photos" / f"knots_piece{pid}.png"
    if faces.exists():
        img = Image.open(faces)
        img.crop((0, 0, img.width, int(img.height * 0.235))).save(OUT / f"{pid}_knot_face.png")

    PANEL.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob(f"{pid}_*.png"):
        shutil.copy(f, PANEL / f.name)
    print("written", sorted(f.name for f in OUT.glob(f"{pid}_*.png")))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 27)
