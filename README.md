# reclaimed-timber-stiffness

**How little do we need to know about each reclaimed timber piece to design with it?**

MaCAD thesis, IAAC 2026–27 · Charles Abi Chahine · Tutor: Gabriella Rossi

Reclaimed spruce battens differ piece by piece. Measuring each one fully (bending test, CT) is expensive; cheap measurements (a vibration test, photos) know less. This repo tests how much each measurement tells a simple design: single battens on two supports, checked against the serviceability limits (deflection, floor vibration) of three uses of rising demand, under Danish rules.

Method: an **ablation study**. Start from the full data, replace it with what a cheaper measurement would know, run the same design check, and count how often the design wrongly accepts or rejects a piece.

## Methods diagram

![Methods diagram](diagrams/methods.svg)

Dashed boxes = stages (tool in small text) · rectangles = processes · parallelograms = data · dashed arrows = loops back · grey dashed = to come. Style after Rossi & Nicholas (2018), *Re/Learning the Wheel*, ACADIA, Fig. 8.

To update: edit `diagrams/methods.mmd`, then `python -I -X utf8 scripts/export_diagrams.py` (needs Node.js; writes `methods.png/.svg` and a wide `methods_landscape.png/.svg`).

## Set-up

```
python -m venv .venv
.venv\Scripts\activate                 (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -I -X utf8 scripts/download_data.py --fields
```

Open the notebooks in VS Code or `jupyter notebook` with the `.venv` kernel. Run scripts from the repo root, notebooks from `notebooks/`.

## Layout

| Folder | What |
|---|---|
| `notebooks/` | One notebook per stage, numbered |
| `diagrams/` | Methods diagram: `methods.mmd` (source) → `.png` / `.svg` |
| `scripts/` | `download_data.py` (data from Zenodo), `extract_profiles.py` (CT profiles → tables), `knot_map.py` (photos approximated from the CT → knot share), `e1.py` (E1 feasibility and the design check), `export_diagrams.py` (diagram → png/svg) |
| `data/` | Raw data, not in git (see `data/README.md`) |
| `csv/` | Tables the code writes |
| `results/` | Short markdown summaries |
| `plots/` | Figures, one subfolder per topic |

## Notebooks

| # | Notebook | Does |
|---|---|---|
| 00 | `00_DataLoading` | All measurements → one row per piece (`csv/pieces.csv`) |
| 01 | `01_FeatureInspection` | Distributions, correlations, all 53 stiffness profiles, unevenness, on edge vs flatwise |
| 02 | `02_KnotMap` | Photos approximated from the CT: what they look like, checks against visual grades and CT soft spots |
| 03 | `03_E1_Feasibility` | E1: every use and span with measured stiffness; where stiffness decides; the three spans chosen (1.5 · 1.8 · 2.1 m) → `csv/e1_cases.csv` |
| 04 | `04_Ablation` | Each measurement predicts stiffness (leave-one-out; linear, random forest, XGBoost) → design check → wrongly accepted / rejected, bootstrap ranges, paired model comparison |

E2 (prediction per measurement) is inside `04_Ablation`.

## Order to run

1. `python scripts/download_data.py --fields`
2. `python scripts/extract_profiles.py`
3. `python scripts/knot_map.py`
4. `notebooks/00_DataLoading` → `01_FeatureInspection` → `02_KnotMap` → `03_E1_Feasibility` → `04_Ablation`

## Runs compared

| Run | Method | Status |
|---|---|---|
| Floor | Class value (C24) / batch mean | done |
| 1 | Vibration (+ moisture) | done |
| 2 | Photos → knot map (approximated from the CT faces) | done as one number |
| 3 | Vibration + photos | done as one number; as a cheap profile to come |
| 4 | CT stiffness profile | done as one number; as a profile to come |
| Truth | Bending test | reference |

## Data and credit

All measurements come from:

- Huber J.A.J., Svilans T., Kauniste M., Vonk N.H., Broman O., Tuhkanen E., Wuyts W., Just A., Tamke M., Ramsgaard Thomsen M. (2026). Comparative evaluation of non-destructive and CT-derived indicators for stiffness assessment of reclaimed Norway spruce timber. *Eur J Wood Wood Prod* 84:81. https://doi.org/10.1007/s00107-026-02433-1
- Dataset: https://doi.org/10.5281/zenodo.17682667 (CC BY 4.0). The tables in `csv/` are derived from it.
