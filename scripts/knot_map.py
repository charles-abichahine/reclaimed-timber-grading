"""Run 2 · Photos approximated from the CT: the outer layer of each face → a knot map → knot share along the piece.

Run:  python -I -X utf8 scripts/knot_map.py              (from the repo root, in the .venv)
      python -I -X utf8 scripts/knot_map.py --show 13 27  (also draw the face images of these pieces)
Reads data/huber2026/CM-models/board_NN_CM.vti (Huber et al. 2026, Zenodo 17682667, CM-models.tar.gz,
get it with download_data.py --fields) and csv/profiles_sections.csv (for the trimmed ends).
Writes csv/knots_sections.csv, csv/knots_pieces.csv, results/knots_summary.md, plots/photos/.

What a photo sees is colour; the CT sees density. Knots are denser than the wood around them, so a thin
outer layer of the CT density stands in for a photo of each face. This is the CT's view of a photo, not a
photo: stated as an assumption in the thesis.

Steps per piece (CT grid: 10 mm along the piece, 1 mm across):
1. Each of the 4 faces: mean density of the outer DEPTH mm of wood → one image (across × along).
2. Compare each row with its own median along the piece: growth rings run along the length and stay at
   their row's level; knots cut across rows. Smooth across the face (MEDIAN mm).
3. Knot = denser than KNOT_FACTOR × that row level; spots under MIN_PIXELS or thinner than MIN_ACROSS mm
   across the face are dropped (ring segments).
4. Made worse on purpose, as a phone would be: each spot is missed with probability MISS (seeded).
5. Knot share per 10 mm section = knot pixels ÷ face pixels over all 4 faces; per piece the worst and mean
   share over a 10 cm window, the way grading rules look at the worst part.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
VTI = ROOT / "data" / "huber2026" / "CM-models"

DEPTH = 2             # mm of wood under each face
MEDIAN = 5            # mm, smoothing across the face
KNOT_FACTOR = 1.30    # × the typical density of the same row along the piece
MIN_PIXELS = 3        # 3 × (10 mm × 1 mm) = 30 mm²
MIN_ACROSS = 5        # mm; ring segments are thinner
MISS = 0.10           # share of spots a phone photo misses
RHO_CLIP = (0, 1200)  # kg/m³; outside is scan noise or metal
WINDOW = 10           # sections = 10 cm
FACES = {"side A": (1, False), "side B": (1, True), "edge A": (0, False), "edge B": (0, True)}


def read_vti(path):
    """CM model as arrays (z, y, x): raw appended Float64, header UInt64, as written by Huber et al."""
    raw = path.read_bytes()
    head = raw[:4000].decode("latin1")
    ext = [int(v) for v in re.search(r'WholeExtent="([^"]+)"', head).group(1).split()]
    shape = (ext[5] - ext[4] + 1, ext[3] - ext[2] + 1, ext[1] - ext[0] + 1)
    tag = b'<AppendedData encoding="raw">'
    start = raw.index(b"_", raw.index(tag) + len(tag)) + 1
    out = {}
    for name, off in re.findall(r'DataArray Name="(\w+)"[^>]*offset="(\d+)"', head):
        p = start + int(off)
        n = int(np.frombuffer(raw[p:p + 8], dtype="<u8")[0])
        out[name] = np.frombuffer(raw[p + 8:p + 8 + n], dtype="<f8").reshape(shape)
    return out


def face_image(rho, mask, axis, far):
    """Mean density of the outer DEPTH mm of wood seen from one face: (across, along). NaN where no wood."""
    m, r = np.moveaxis(mask, axis, 0), np.moveaxis(rho, axis, 0)
    if far:
        m, r = m[::-1], r[::-1]
    first = np.argmax(m, axis=0)
    has = m.any(axis=0)
    layers = [np.take_along_axis(r, np.clip(first + d, 0, m.shape[0] - 1)[None], 0)[0] for d in range(DEPTH)]
    img = np.mean(layers, axis=0)
    img[~has] = np.nan
    return img


def knots(img, rng):
    """Knot mask of one face image."""
    valid = ~np.isnan(img)
    filled = np.where(valid, np.clip(img, *RHO_CLIP), np.nanmedian(img))
    # each row against its own median along the piece: growth rings run along the length, knots cut across
    row_ref = np.nanmedian(np.where(valid, filled, np.nan), axis=1, keepdims=True)
    ratio = filled / np.where(np.isnan(row_ref) | (row_ref <= 0), np.nanmedian(filled), row_ref)
    smooth = ndimage.median_filter(ratio, size=(MEDIAN, 1))
    k = (smooth > KNOT_FACTOR) & valid
    lab, n = ndimage.label(k)
    idx = range(1, n + 1)
    sizes = ndimage.sum(k, lab, idx)
    across = np.array([sl[0].stop - sl[0].start for sl in ndimage.find_objects(lab)]) if n else np.array([])
    keep = (sizes >= MIN_PIXELS) & (across >= MIN_ACROSS) & (rng.random(n) >= MISS)
    return np.isin(lab, np.flatnonzero(keep) + 1), valid, int(keep.sum())


def piece(pid, x_keep):
    """Knot share per section (trimmed like the CT profiles) and the face images, for one piece."""
    f = read_vti(VTI / f"board_{pid:02d}_CM.vti")
    rho, mask = f["rho"], f["mask"] > 0.5
    rng = np.random.default_rng(pid)
    knot_px = np.zeros(rho.shape[2])
    face_px = np.zeros(rho.shape[2])
    faces, n_spots = {}, 0
    for name, (axis, far) in FACES.items():
        img = face_image(rho, mask, axis, far)
        k, valid, n = knots(img, rng)
        knot_px += k.sum(axis=0)
        face_px += valid.sum(axis=0)
        n_spots += n
        faces[name] = (img, k)
    x = np.arange(rho.shape[2]) * 0.01
    s = pd.DataFrame({"x_m": np.round(x, 2), "knot_share": np.divide(knot_px, face_px, out=np.zeros_like(knot_px),
                                                                      where=face_px > 0)})
    s = s[s.x_m.isin(np.round(x_keep, 2))].reset_index(drop=True)
    s["knot_share_10cm"] = s.knot_share.rolling(WINDOW, center=True, min_periods=WINDOW // 2).mean()
    return s, faces, n_spots


def draw(pid, faces, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(faces), 1, figsize=(16, 9))
    for ax, (name, (img, k)) in zip(axes, faces.items()):
        ax.imshow(img, aspect="auto", cmap="gray_r", vmin=np.nanpercentile(img, 2), vmax=np.nanpercentile(img, 99.5),
                  extent=[0, img.shape[1] * 10, 0, img.shape[0]], origin="lower")
        ax.contour(k, levels=[0.5], colors="red", linewidths=0.8, origin="lower",
                   extent=[0, img.shape[1] * 10, 0, img.shape[0]])
        ax.set_title(f"piece {pid} · {name} · outer {DEPTH} mm density (dark = dense), red = marked knot", fontsize=9)
        ax.set_ylabel("mm")
    axes[-1].set_xlabel("position along the piece (mm)")
    plt.tight_layout()
    plt.savefig(path, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", type=int, nargs="*", default=[13, 27, 14], help="pieces to draw")
    args = ap.parse_args()

    trimmed = pd.read_csv(ROOT / "csv" / "profiles_sections.csv", usecols=["ID", "x_m"])
    out_plots = ROOT / "plots" / "photos"
    out_plots.mkdir(parents=True, exist_ok=True)

    sections, pieces = [], []
    for pid, g in trimmed.groupby("ID"):
        s, faces, n_spots = piece(pid, g.x_m.to_numpy())
        s.insert(0, "ID", pid)
        sections.append(s)
        pieces.append(dict(ID=pid, knot_share_mean=s.knot_share.mean(), knot_share_max10=s.knot_share_10cm.max(),
                           n_spots=n_spots))
        if pid in args.show:
            draw(pid, faces, out_plots / f"knots_piece{pid:02d}.png")
        print(f"piece {pid:2d}: {n_spots:3d} spots, mean share {s.knot_share.mean():.3f}, worst 10 cm {s.knot_share_10cm.max():.3f}")

    sec = pd.concat(sections, ignore_index=True)
    pcs = pd.DataFrame(pieces).set_index("ID")
    sec.round(4).to_csv(ROOT / "csv" / "knots_sections.csv", index=False)
    pcs.round(4).to_csv(ROOT / "csv" / "knots_pieces.csv")
    (ROOT / "results" / "knots_summary.md").write_text(
        "# Knot map · summary\n\n"
        f"Settings: outer {DEPTH} mm · smoothing {MEDIAN} mm across · knot > {KNOT_FACTOR} × the row's median "
        f"density along the piece · spots ≥ {MIN_PIXELS * 10} mm² and ≥ {MIN_ACROSS} mm across · "
        f"{MISS:.0%} of spots missed on purpose.\n\n"
        f"| | Mean | Min | Max |\n|---|---|---|---|\n"
        f"| Knot share, whole piece | {pcs.knot_share_mean.mean():.3f} | {pcs.knot_share_mean.min():.3f} | {pcs.knot_share_mean.max():.3f} |\n"
        f"| Knot share, worst 10 cm | {pcs.knot_share_max10.mean():.3f} | {pcs.knot_share_max10.min():.3f} | {pcs.knot_share_max10.max():.3f} |\n"
        f"| Spots per piece | {pcs.n_spots.mean():.0f} | {pcs.n_spots.min()} | {pcs.n_spots.max()} |\n",
        encoding="utf-8")
    print("saved csv/knots_sections.csv, csv/knots_pieces.csv")


if __name__ == "__main__":
    main()
