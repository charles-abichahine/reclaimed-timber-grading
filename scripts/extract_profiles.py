"""Step 3 · CT profiles: Huber's per-section stiffness along each piece, as one clean table.

Run:  python -I -X utf8 scripts/extract_profiles.py      (from the repo root, in the .venv)
Reads data/huber2026/profiles/hdf5/board_NN.h5 (Huber et al. 2026,
Zenodo 17682667, profiles.tar.gz). Writes csv/profiles_sections.csv, csv/profiles_pieces.csv and
results/profiles_summary.md.

Source of the values: Huber's continuum model (CM) from the CT, one section every 10 mm.
- on edge  = bending about the strong axis (EI_y), as the battens are used
- flatwise = bending about the weak axis (EI_z), as Huber's bending tests were done
FE totals (52 pieces) are kept per piece only, as a second model.

Trimming (22 Oct, from the data):
- drop sections with no wood (mask 0; the first section of every piece)
- from each end, drop sections whose area is under 90 % of the piece's median area
  (partial last section; broken ends of pieces 25 and 44)
- inner sections under 90 % area are kept and flagged (holes, wane): 11 sections in 6 pieces
Pieces 25, 42, 44 are kept but marked not valid (paper section 3.1), as in E1.
"""
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
H5 = ROOT / "data" / "huber2026" / "profiles" / "hdf5"

EXCLUDED = [25, 42, 44]
MIN_AREA = 0.9          # share of the piece's median section area


def read(path):
    """One piece: per-section values from the CM model, plus FE totals if present."""
    with h5py.File(path, "r") as f:
        s = pd.DataFrame({
            "x_m": f["CM_properties/x"][()],
            "wood": f["CM_properties/mask"][()],
            "area_mm2": f["CM_properties/geometric/A"][()] * 1e6,
            "rho": f["CM_properties/rho"][()],
            "E_edge_GPa": f["CM_results/E_EI_y_geom"][()] / 1e9,
            "E_flat_GPa": f["CM_results/E_EI_z_geom"][()] / 1e9,
            "EI_edge_kNm2": f["CM_properties/stiffnesses/EI_y_geom"][()] / 1e3,
            "EI_flat_kNm2": f["CM_properties/stiffnesses/EI_z_geom"][()] / 1e3,
        })
        fe = {k: f[f"results_{k}/moe_total"][()] / 1e9 if f"results_{k}" in f else np.nan
              for k in ("0deg", "90deg")}
    return s, fe


def trim(s):
    """Drop empty sections and short ends; flag thin sections inside."""
    s = s[s.wood].copy()
    s["area_ratio"] = s.area_mm2 / s.area_mm2.median()
    ok = (s.area_ratio >= MIN_AREA).to_numpy()
    first, last = np.argmax(ok), len(ok) - 1 - np.argmax(ok[::-1])
    cut = (s.x_m.iloc[first] - s.x_m.iloc[0], s.x_m.iloc[-1] - s.x_m.iloc[last])
    s = s.iloc[first:last + 1]
    s["thin"] = s.area_ratio < MIN_AREA
    return s.drop(columns="wood"), cut


def main():
    sections, pieces = [], []
    for path in sorted(H5.glob("board_*.h5")):
        pid = int(path.stem.split("_")[1])
        s, fe = read(path)
        s, (cut_start, cut_end) = trim(s)
        s.insert(0, "ID", pid)
        sections.append(s)
        pieces.append(dict(
            ID=pid, valid=pid not in EXCLUDED, n_sections=len(s),
            length_kept_m=s.x_m.iloc[-1] - s.x_m.iloc[0] + 0.01,
            cut_start_m=cut_start, cut_end_m=cut_end, n_thin=int(s.thin.sum()),
            E_edge_mean=s.E_edge_GPa.mean(), E_edge_p05=s.E_edge_GPa.quantile(0.05),
            E_edge_min=s.E_edge_GPa.min(), E_flat_mean=s.E_flat_GPa.mean(),
            edge_over_flat=s.E_edge_GPa.mean() / s.E_flat_GPa.mean(),
            EI_edge_min_kNm2=s.EI_edge_kNm2.min(), rho_mean=s.rho.mean(),
            FE_E_edge=fe["0deg"], FE_E_flat=fe["90deg"],
        ))
    sec = pd.concat(sections, ignore_index=True)
    pcs = pd.DataFrame(pieces).set_index("ID")
    sec.round(4).to_csv(ROOT / "csv" / "profiles_sections.csv", index=False)
    pcs.round(4).to_csv(ROOT / "csv" / "profiles_pieces.csv")
    write_summary(sec, pcs)


def write_summary(sec, pcs):
    v = pcs[pcs.valid]
    fe = v.dropna(subset=["FE_E_edge"])
    lines = [
        "# CT profiles · summary",
        "",
        "Written by extract_profiles.py. Values from Huber's continuum model (CT), one section per 10 mm.",
        "",
        "| | All 56 | Valid 53 |",
        "|---|---|---|",
        f"| Sections kept | {len(sec)} | {int(v.n_sections.sum())} |",
        f"| Trimmed at the ends, per piece | mean {pcs.cut_start_m.add(pcs.cut_end_m).mean()*1000:.0f} mm, "
        f"max {pcs.cut_start_m.add(pcs.cut_end_m).max()*1000:.0f} mm (piece {pcs.cut_start_m.add(pcs.cut_end_m).idxmax()}) "
        f"| mean {v.cut_start_m.add(v.cut_end_m).mean()*1000:.0f} mm, max {v.cut_start_m.add(v.cut_end_m).max()*1000:.0f} mm |",
        f"| Thin sections kept inside (< {MIN_AREA:.0%} area) | {int(pcs.n_thin.sum())} in {int((pcs.n_thin > 0).sum())} pieces "
        f"| {int(v.n_thin.sum())} in {int((v.n_thin > 0).sum())} pieces |",
        f"| Stiffness on edge, piece mean (GPa) | {pcs.E_edge_mean.mean():.2f} ({pcs.E_edge_mean.min():.2f}–{pcs.E_edge_mean.max():.2f}) "
        f"| {v.E_edge_mean.mean():.2f} ({v.E_edge_mean.min():.2f}–{v.E_edge_mean.max():.2f}) |",
        f"| Weakest 5 % of a piece ÷ its mean | {(pcs.E_edge_p05 / pcs.E_edge_mean).mean():.2f} "
        f"(lowest {(pcs.E_edge_p05 / pcs.E_edge_mean).min():.2f}) | {(v.E_edge_p05 / v.E_edge_mean).mean():.2f} "
        f"(lowest {(v.E_edge_p05 / v.E_edge_mean).min():.2f}) |",
        f"| On edge ÷ flatwise, CM | {pcs.edge_over_flat.mean():.3f} ({pcs.edge_over_flat.min():.3f}–{pcs.edge_over_flat.max():.3f}) "
        f"| {v.edge_over_flat.mean():.3f} ({v.edge_over_flat.min():.3f}–{v.edge_over_flat.max():.3f}) |",
        f"| On edge ÷ flatwise, FE ({len(fe)} valid pieces) | | {(fe.FE_E_edge / fe.FE_E_flat).mean():.3f} "
        f"({(fe.FE_E_edge / fe.FE_E_flat).min():.3f}–{(fe.FE_E_edge / fe.FE_E_flat).max():.3f}) |",
        "",
        "Files: `profiles_sections.csv` (one row per section: ID, x_m, area, density, E and EI on edge and flatwise, "
        "area_ratio, thin) · `profiles_pieces.csv` (one row per piece).",
    ]
    (ROOT / "results" / "profiles_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
