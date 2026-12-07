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

Bending zones (1 Nov, step 1a of the section decision): where Huber's 3 bending zones sit on the CT profile.
Not given in the dataset; found by matching Huber's `CM_E_EI_z_geom_zonemean` exactly (all 160 zone values):
- zone 1 = sections 3 to 84 from the start (82 sections, 30–850 mm)
- zone 2 = 81 sections in the middle
- zone 3 = the last 81 sections, ending 3 sections before the end
Each about 0.81 m, the 810 mm bending span (paper Fig. 6). Zones overlap on short pieces.
Huber's table has no CT zone 2 and 3 for pieces 7, 27, 38, 42; the same rule fills them here.
Writes csv/zones_ct.csv and results/zones_summary.md.

Sections of 0.8 m (3 Nov, step 2a of the combined method, 02-proposal/session-04/method-combined.md):
- on the trimmed profile, as many whole 0.8 m sections as fit (80 sections of 10 mm each)
- centred: the offcut is split equally between the two ends
- the CT stiffness of each section is the target; C24 = 11 GPa is the pass/fail threshold
Also checks the offcuts: are they stiffer than what is kept, and would the best placement (which needs the CT) change much?
Writes csv/sections_ct.csv and results/sections_summary.md.
"""
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
H5 = ROOT / "data" / "huber2026" / "profiles" / "hdf5"

SUMMARY = ROOT / "data" / "huber2026" / "result_summary.csv"

EXCLUDED = [25, 42, 44]
MIN_AREA = 0.9          # share of the piece's median section area
ZONE_N = 81             # sections per bending zone (zone 1 has 82)
ZONE_GAP = 3            # sections left out at each end
SECTION_N = 80          # 0.8 m sections, in 10 mm CT sections
C24_E = 11.0            # GPa, EN 338 mean E of C24


def zone_windows(n):
    """Section index ranges [start, stop) of Huber's bending zones 1-3, for a profile of n sections."""
    mid = int(np.ceil((n - ZONE_N) / 2))
    return {1: (ZONE_GAP, ZONE_GAP + ZONE_N + 1),
            2: (mid, mid + ZONE_N),
            3: (n - ZONE_GAP - ZONE_N, n - ZONE_GAP)}


def zones(s, pid):
    """CT values averaged over each bending zone, on the untrimmed profile (as Huber did)."""
    rows = []
    for z, (a, b) in zone_windows(len(s)).items():
        w = s.iloc[a:b]
        rows.append(dict(ID=pid, zone=z, x_start_m=w.x_m.iloc[0], x_end_m=w.x_m.iloc[-1] + 0.01,
                         E_flat_GPa=w.E_flat_GPa.mean(), E_edge_GPa=w.E_edge_GPa.mean(),
                         EI_edge_min_kNm2=w.EI_edge_kNm2.min(), rho=w.rho.mean()))
    return rows


def cut(s, pid):
    """Centred 0.8 m sections on the trimmed profile, plus a check of the offcut and of every other placement."""
    E = s.E_edge_GPa.to_numpy()
    k = len(s) // SECTION_N
    spare = len(s) - k * SECTION_N
    start = spare // 2

    def means(a):
        return [E[a + i * SECTION_N: a + (i + 1) * SECTION_N].mean() for i in range(k)]

    rows = []
    for i in range(k):
        w = s.iloc[start + i * SECTION_N: start + (i + 1) * SECTION_N]
        rows.append(dict(ID=pid, section=i + 1, x_start_m=w.x_m.iloc[0], x_end_m=w.x_m.iloc[-1] + 0.01,
                         E_edge_GPa=w.E_edge_GPa.mean(), E_flat_GPa=w.E_flat_GPa.mean(),
                         EI_edge_min_kNm2=w.EI_edge_kNm2.min(), rho=w.rho.mean(), n_thin=int(w.thin.sum())))
    kept = np.zeros(len(s), bool)
    kept[start:start + k * SECTION_N] = True
    shifts = [means(a) for a in range(spare + 1)]           # every placement, 10 mm steps
    check = dict(ID=pid, n_sections=k, offcut_m=spare / 100,
                 E_kept=E[kept].mean(), E_offcut=E[~kept].mean() if spare else np.nan,
                 weakest_kept=min(means(start), default=np.nan),
                 weakest_best=max((min(m) for m in shifts if m), default=np.nan),
                 pass_centred=sum(e >= C24_E for e in means(start)),
                 pass_best=max(sum(e >= C24_E for e in m) for m in shifts))
    return rows, check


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
    sections, pieces, zone_rows, cut_rows, checks = [], [], [], [], []
    for path in sorted(H5.glob("board_*.h5")):
        pid = int(path.stem.split("_")[1])
        s, fe = read(path)
        zone_rows += zones(s, pid)
        s, (cut_start, cut_end) = trim(s)
        rows, check = cut(s, pid)
        cut_rows += rows
        checks.append(check)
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
    write_zones(pd.DataFrame(zone_rows))
    write_sections(pd.DataFrame(cut_rows), pd.DataFrame(checks).set_index("ID"))


def write_sections(cs, ck):
    """Section table, and the offcut check on the valid pieces."""
    cs.insert(1, "valid", ~cs.ID.isin(EXCLUDED))
    cs["passes_C24"] = cs.E_edge_GPa >= C24_E
    cs.round(4).to_csv(ROOT / "csv" / "sections_ct.csv", index=False)

    v, c = cs[cs.valid], ck[~ck.index.isin(EXCLUDED)]
    counts = c.n_sections.value_counts().sort_index()
    gain = c.weakest_best - c.weakest_kept
    lines = [
        "# 0.8 m sections on the CT profile · summary",
        "",
        "Written by extract_profiles.py. Whole 0.8 m sections, centred on the trimmed CT profile; "
        f"target = CT stiffness on edge; pass/fail at C24 ({C24_E:.0f} GPa, EN 338).",
        "",
        "| | Valid pieces |",
        "|---|---|",
        f"| Pieces · sections | {len(c)} · {len(v)} ({', '.join(f'{n} pieces × {k}' for k, n in counts.items())}) |",
        f"| Pieces too short for one section | {int((ck.n_sections == 0).sum())} |",
        f"| Section stiffness on edge (GPa) | mean {v.E_edge_GPa.mean():.2f}, {v.E_edge_GPa.min():.2f}–{v.E_edge_GPa.max():.2f} |",
        f"| Pass C24 | {int(v.passes_C24.sum())} of {len(v)} ({v.passes_C24.mean():.0%}) |",
        f"| Pieces with sections on both sides of C24 | {int(v.groupby('ID').passes_C24.nunique().eq(2).sum())} |",
        f"| Share of the section variance inside pieces | "
        f"{(v.E_edge_GPa - v.groupby('ID').E_edge_GPa.transform('mean')).var() / v.E_edge_GPa.var():.0%} |",
        f"| Sections with thin 10 mm slices inside (< {MIN_AREA:.0%} area) | {int((v.n_thin > 0).sum())} |",
        "",
        "## Offcuts: was the better timber left out?",
        "",
        "| Check | Value |",
        "|---|---|",
        f"| Offcut, total | {c.offcut_m.sum():.1f} m of {c.offcut_m.sum() + len(v) * SECTION_N / 100:.1f} m CT length "
        f"({c.offcut_m.sum() / (c.offcut_m.sum() + len(v) * SECTION_N / 100):.0%}); per piece median {c.offcut_m.median():.2f} m |",
        f"| Mean stiffness, kept vs offcut (GPa) | {c.E_kept.mean():.2f} vs {c.E_offcut.mean():.2f} |",
        f"| Offcut stiffer than the kept part of its piece | {int((c.E_offcut > c.E_kept).sum())} of {len(c)} pieces |",
        f"| Offcut stiffer than the weakest kept section | {int((c.E_offcut > c.weakest_kept).sum())} of {len(c)} pieces |",
        f"| Best placement (needs the CT): gain in the weakest section | median {gain.median():.2f} GPa "
        f"({(gain / c.weakest_kept).median():.1%}), at most {gain.max():.2f} |",
        f"| Pass C24: centred vs best placement | {int(c.pass_centred.sum())} vs {int(c.pass_best.sum())} of {len(v)}; "
        f"{int((c.pass_best > c.pass_centred).sum())} pieces change |",
        "",
        "Centred is a fixed rule: choosing the best placement would need the CT, which the cheap measurements are meant to replace.",
        "",
        "Files: `sections_ct.csv` (one row per piece and section: position, CT stiffness on edge and flatwise, "
        "weakest EI on edge, density, thin slices, passes C24).",
    ]
    (ROOT / "results" / "sections_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def write_zones(zn):
    """Zone table, checked against Huber's own zone means, and the zone order against the bending test."""
    hub = pd.read_csv(SUMMARY).rename(columns={"Zone": "zone"})
    zn = zn.merge(hub[["ID", "zone", "CM_E_EI_z_geom_zonemean", "E_m,g,shear"]], on=["ID", "zone"])
    zn.insert(1, "valid", ~zn.ID.isin(EXCLUDED))
    huber = zn.CM_E_EI_z_geom_zonemean / 1e9
    zn["from_huber_table"] = huber.notna()
    err = ((zn.E_flat_GPa - huber).abs() / huber).max()
    zn["E_bending_zone"] = zn.pop("E_m,g,shear")
    zn.drop(columns="CM_E_EI_z_geom_zonemean").round(4).to_csv(ROOT / "csv" / "zones_ct.csv", index=False)

    # order: do the CT and the bending test rank the zones of a piece the same way?
    v = zn[zn.valid].dropna(subset=["E_bending_zone"])
    E = v.pivot(index="ID", columns="zone", values="E_bending_zone")
    C = v.pivot(index="ID", columns="zone", values="E_flat_GPa")
    dE, dC = E.sub(E.mean(axis=1), axis=0), C.sub(C.mean(axis=1), axis=0)
    spread = (E.max(axis=1) - E.min(axis=1)) / E.mean(axis=1)

    def agree(k, rev):
        c = dC.loc[k, [3, 2, 1]] if rev else dC.loc[k]
        r = np.corrcoef(dE.loc[k].values.ravel(), c.values.ravel())[0, 1]
        return f"r {r:.2f} · weakest zone the same in {(dE.loc[k].values.argmin(1) == c.values.argmin(1)).mean():.0%}"

    overlap = zn[zn.zone == 1].x_end_m.values - zn[zn.zone == 2].x_start_m.values
    lines = [
        "# Bending zones on the CT profile · summary",
        "",
        "Written by extract_profiles.py. Where Huber's 3 bending zones sit on the CT profile (not given in the dataset).",
        "",
        "| | |",
        "|---|---|",
        "| Rule | zone 1 = 30–850 mm from the CT start · zone 2 = middle 810 mm · zone 3 = last 810 mm, ending 30 mm before the end |",
        f"| Match with Huber's CT zone means | {int(zn.from_huber_table.sum())} of {len(zn)} zones, largest difference {err:.1e} (exact) |",
        f"| Filled here (no CT zone value in Huber's table) | {int((~zn.from_huber_table).sum())} zones: pieces "
        f"{', '.join(map(str, sorted(zn[~zn.from_huber_table].ID.unique())))} |",
        f"| Zones 1 and 2 overlap | in {(overlap > 0).sum()} of 56 pieces, by up to {overlap.max() * 1000:.0f} mm |",
        "",
        f"## Zone order: CT vs bending test ({len(E)} valid pieces)",
        "",
        "Inside each piece: zone value minus the piece mean, CT (flatwise) against the bending test. Chance for the weakest zone: 33 %.",
        "",
        "| Pieces | Same order | Order reversed (zone 1 ↔ 3) |",
        "|---|---|---|",
    ]
    for thr in (0, 0.1, 0.2):
        k = spread.index[spread >= thr]
        label = "all" if thr == 0 else f"bending zones differ ≥ {thr:.0%}"
        lines.append(f"| {label} ({len(k)}) | {agree(k, False)} | {agree(k, True)} |")
    lines += [
        "",
        f"Spread inside a piece (max − min) ÷ mean: bending {spread.mean():.1%}, "
        f"CT {((C.max(axis=1) - C.min(axis=1)) / C.mean(axis=1)).mean():.1%}.",
        "",
        "Files: `zones_ct.csv` (one row per piece and zone: position, CT stiffness flatwise and on edge, "
        "weakest EI on edge, density, measured bending stiffness of the zone).",
    ]
    (ROOT / "results" / "zones_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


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
