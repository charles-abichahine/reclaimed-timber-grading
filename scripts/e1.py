"""E1 · Feasibility: how many reclaimed battens pass each load and span, using their measured stiffness.

Run:  python -I -X utf8 scripts/e1.py      (from the repo root, in the .venv)
Reads data/huber2026/result_summary.csv (Huber et al. 2026,
Zenodo 17682667). Writes csv/e1_results.csv, results/e1_results.md and plots/e1/e1_passrate.png.

Decisions of 18 Oct 2026 (thesis decisions log):
- serviceability only (deflection, floor vibration); strength not checked
- flatwise stiffness used as on-edge, with a +/-15 % sensitivity run
- one system: single battens on edge, simply supported, 600 mm apart
- demand stepped by load (shed -> roof -> light floor) and span
- 53 valid pieces (IDs 25, 42, 44 excluded, paper section 3.1)

Load values are first guesses, not checked against the Danish annexes (parked).
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
CSV = ROOT / "data" / "huber2026" / "result_summary.csv"

EXCLUDED = [25, 42, 44]
SPACING = 0.6                         # m between battens
BEARING = 0.05                        # m on each end
SPANS = [1.5, 1.8, 2.1, 2.4, 2.7]     # m
FACTORS = {"-15%": 0.85, "measured": 1.0, "+15%": 1.15}

# g: own weight of the build-up [kN/m2], q: variable load [kN/m2], kdef: creep (service class)
CASES = [
    dict(key="shed", name="Shed", g=0.3, q=0.8, q_name="snow", kdef=0.8, vib=False),
    dict(key="roof", name="House roof", g=1.0, q=0.8, q_name="snow", kdef=0.6, vib=False),
    dict(key="floor", name="Light floor", g=0.5, q=1.5, q_name="people", kdef=0.6, vib=True),
]
LIMIT_INST = 400      # variable load, at once
LIMIT_FIN = 400       # own weight, long term with creep
LIMIT_VIB = 600       # floor: 1.5 kN/m2, at once (Danish annex simple rule)
Q_VIB = 1.5


def pieces():
    d = pd.read_csv(CSV)
    d = d[~d.ID.isin(EXCLUDED)]
    p = d.groupby("ID").agg(E=("E_m,g,shear", "mean"), b=("b", "mean"), h=("h", "mean"),
                            L=("L", "first"), rho=("density", "first"))
    p["I"] = p.b * p.h**3 / 12                                   # mm4
    p["sw"] = p.rho * p.b * p.h * 1e-6 * 9.81 / 1000             # kN/m = N/mm
    return p


def deflection(w, L, E, I):
    """Midspan deflection [mm] of a simply supported beam, line load w [N/mm], span L [mm]."""
    return 5 * w * L**4 / (384 * E * I)


def utilisation(c, p, L, f):
    """Largest deflection / limit per piece (<= 1 passes)."""
    E = p.E * f
    g = c["g"] * SPACING + p.sw
    q = c["q"] * SPACING
    u = pd.concat([
        deflection(q, L, E, p.I) / (L / LIMIT_INST),
        deflection(g, L, E, p.I) * (1 + c["kdef"]) / (L / LIMIT_FIN),
    ], axis=1)
    if c["vib"]:
        u[2] = deflection(Q_VIB * SPACING, L, E, p.I) / (L / LIMIT_VIB)
    return u.max(axis=1), u.idxmax(axis=1)


def fits(p, span):
    """Pieces long enough for a span [m], with BEARING on each support."""
    return p[p.L >= span * 1000 + 2 * BEARING * 1000 - 1e-6]


def table(p):
    """Pass rates for every case and span, with measured stiffness and ±15 %."""
    names = {0: "variable load at once", 1: "own weight long term", 2: "vibration"}
    rows = []
    for c in CASES:
        for span in SPANS:
            L = span * 1000
            fit = fits(p, span)
            row = dict(case=c["name"], span_m=span, n_fit=len(fit))
            for label, f in FACTORS.items():
                if len(fit) == 0:
                    row[f"pass_{label}"] = None
                    continue
                u, gov = utilisation(c, fit, L, f)
                row[f"pass_{label}"] = (u <= 1).mean()
                if label == "measured":
                    row["median_util"] = u.median()
                    row["governs"] = names[gov.mode().iloc[0]]
            rows.append(row)
    return pd.DataFrame(rows)


def main():
    p = pieces()
    r = table(p)
    r.to_csv(ROOT / "csv" / "e1_results.csv", index=False)

    with open(ROOT / "results" / "e1_results.md", "w", encoding="utf-8") as fh:
        fh.write(f"# E1 results\n\n{len(p)} valid pieces, mean stiffness {p.E.mean()/1000:.1f} GPa.\n\n")
        fh.write("| Case | Span | Pieces long enough | Pass (measured) | Pass (−15%) | Pass (+15%) | Median use of limit | Governs |\n")
        fh.write("|---|---|---|---|---|---|---|---|\n")
        for _, x in r.iterrows():
            pc = lambda v: "–" if pd.isna(v) else f"{v:.0%}"
            mu = "–" if pd.isna(x.get("median_util")) else f"{x.median_util:.0%}"
            fh.write(f"| {x.case} | {x.span_m:.1f} m | {x.n_fit} | {pc(x['pass_measured'])} | "
                     f"{pc(x['pass_-15%'])} | {pc(x['pass_+15%'])} | {mu} | {x.get('governs') or '–'} |\n")
    print((ROOT / "results" / "e1_results.md").read_text(encoding="utf-8"))
    try:
        plot(r)
    except ModuleNotFoundError:
        print("matplotlib not installed: no png")


def plot(r):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    cases = [c["name"] for c in CASES]
    grid = np.full((len(cases), len(SPANS)), np.nan)
    for i, cn in enumerate(cases):
        for j, s in enumerate(SPANS):
            v = r[(r.case == cn) & (r.span_m == s)]["pass_measured"].iloc[0]
            grid[i, j] = np.nan if v is None or pd.isna(v) else v
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=150)
    ax.imshow(grid, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    for i, cn in enumerate(cases):
        for j, s in enumerate(SPANS):
            x = r[(r.case == cn) & (r.span_m == s)].iloc[0]
            if x.n_fit == 0:
                ax.text(j, i, "no piece\nlong enough", ha="center", va="center", fontsize=8, color="#555")
                continue
            ax.text(j, i, f"{x['pass_measured']:.0%}\n(±15%: {x['pass_-15%']:.0%}–{x['pass_+15%']:.0%})\n"
                          f"{x.n_fit} pieces", ha="center", va="center", fontsize=8)
    ax.set_xticks(range(len(SPANS)), [f"{s:.1f} m" for s in SPANS])
    ax.set_yticks(range(len(cases)), cases)
    ax.set_xlabel("Span")
    ax.set_title("E1 · Share of pieces passing, with measured stiffness (53 valid battens)", fontsize=10)
    fig.tight_layout()
    fig.savefig(ROOT / "plots" / "e1" / "e1_passrate.png")


if __name__ == "__main__":
    main()
