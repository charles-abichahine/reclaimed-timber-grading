# Grading reclaimed spruce battens from hand-held measurements

**Can hand-held measurements tell which use a reclaimed spruce batten can go into?**

A design-based approach to structural grading: the exact stiffness of a batten does not need to be known; a prediction that sends it to the right use is enough.

MaCAD thesis, IAAC 2026–27 · Charles Abi Chahine · Tutor: Gabriella Rossi

Reclaimed structural timber carries the grade it was given at the sawmill, and that grade may no longer describe it. This repo uses the open dataset of Huber et al. (2026): 53 reclaimed Norway spruce battens, all graded C24 when new, with 159 zones tested in bending. It answers two questions.

- **Prediction.** How much of the bending stiffness can vibration, moisture and weight recover? Each measurement is fitted to the bending stiffness by linear regression and tested on battens it has not seen (notebooks 03 to 08 and 11).
- **Usability.** Does a batten graded this way hold in the use its grade allows? The predicted stiffness is turned into a grade (reject below 7 GPa, C14, C24 from 11 GPa; EN 338 mean stiffness), each batten is sent to a use (C14 to a shed roof, C24 to a house floor), and its deflection is checked with the stiffness measured in the bending test (notebooks 09 and 10).

The one target is the bending test (`E_bending`), the only measured stiffness. The CT scan is one of the measurements.

## Methods diagram

![Methods diagram](diagrams/methods_design.png)

Green = data as given by Huber et al. (2026) · amber = processed in this thesis · grey = the experiments. Rectangles are processes, slanted boxes are data. Source: `diagrams/methods_design.mmd`.

## Results

| | Original grade (C24), no test | Vibration + moisture |
|---|---|---|
| Bending stiffness explained on unseen battens (R²) | −0.20 | 0.56 |
| Zones in the right grade | 41 % | 70 % |
| Battens that deflect over their limit in their use | 20 of 53 (38 %) | 0 |
| Battens within their limit but under-used | 0 | 19 of 53 (36 %) |
| Built from the stock | 57.2 m² of floor, 21.6 m² of it over the limit | 16.2 m² of floor and 20.0 m² of shed roof, none over the limit |

For reference, the bending test itself gives 35.6 m² of floor and 10.8 m² of shed roof. Other measurements, R²: vibration alone 0.41, CT scan 0.23, weighing 0.19, photo knot map 0.11. The check covers deflection only.

Other models on vibration + moisture: ridge, support vector regression and random forest 0.56, k-nearest neighbours 0.54, XGBoost 0.60 with 65 % of the zones in the right grade (linear regression: 70 %). 90 % of the variation of the bending stiffness lies between battens, so a measurement taken once per batten can reach 0.90.

"Original grade (C24)" is the grade the battens were sold with, reused with no test. Notebooks 05 to 10 and their csv files label it `C24 grading`.

## Set-up

```
python -m venv .venv
.venv\Scripts\activate                 (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -I -X utf8 scripts/download_data.py --fields
```

Open the notebooks in VS Code or `jupyter notebook` with the `.venv` kernel. Run scripts from the repo root, notebooks from `notebooks/`.

Notebook `10_Shed` and the scripts `opensees_check.py`, `shed_check.py` and `floor_bay_trial.py` need OpenSees 3.8.0 (https://opensees.berkeley.edu/OpenSees/code/OpenSees3.8.0-x64.exe.zip). Set `OPENSEES_EXE` if it is not in `<home>/OpenSees/OpenSees3.8.0/bin/`.

## Order to run

1. `python scripts/download_data.py --fields`
2. `python scripts/extract_profiles.py`
3. `python scripts/knot_map.py`
4. Notebooks `00` to `11`, in order. `05` and `09` read the predictions `04` saves; `10` reads what `09` saves.

## Notebooks

| # | Notebook | Question | Result |
|---|---|---|---|
| 00 | `00_DataLoading` | What is in the data? | All measurements as one row per batten (`csv/pieces.csv`), per bending zone (`csv/zones.csv`) and per centred 0.8 m section (`csv/sections.csv`) |
| 01 | `01_KnotMap` | What does a photo see? | The photo knot map, feature-engineered from the faces of the CT volume; checked against visual grades and CT soft spots |
| 02 | `02_CTvsBending` | Does the table match Huber's? | Rows, values, zone places and units identical to Huber's table; per batten R² 0.34 (paper 0.33) |
| 03 | `03_Target` | What is predicted, and from which table? | 159 zones: 11 reject, 83 C14, 65 C24 |
| 04 | `04_Benchmark` | How much does each measurement tell about the stiffness? | R²: vibration + moisture 0.56, vibration 0.41, CT scan 0.23, weighing 0.19, photo 0.11 |
| 05 | `05_Grades` | Does that give the right grade? | Vibration + moisture: 70 % right, 11 % too high, 3 of 11 rejects found |
| 06 | `06_Moisture` | Why does the moisture reading help? | Wet battens read too stiff; recomputed from the weighed density 0.57; EN 384 rule 0.32 |
| 07 | `07_InsideBatten` | Does any measurement find the weakest zone of a batten? | No: CT 15 of 53 battens, photo 23 of 53, chance 1 in 3 |
| 08 | `08_Checks` | Would another model do better? | No: random forest 0.56, logistic regression 72 % right grade, all 9 cheap inputs 0.54 |
| 09 | `09_DesignCheck` | Does a graded batten hold in the use its grade allows? | Original grade (C24): 20 of 53 battens sent to the floor deflect over the limit (38 %). Vibration + moisture: none over its limit, 19 under-used (36 %). In area: 16.2 m² of floor where 35.6 m² is possible |
| 10 | `10_Shed` | What does the stock build? | One shed uses 29 battens. Original grade (C24): 3 % of 500 sheds pass. Vibration + moisture: every shed passes. A floor on its own: with original grade (C24) 4 % of the floors of 6 joists have no joist over its limit; with vibration + moisture every floor, up to 15 joists (9.0 m). Five shed designs: Original grade (C24) passes in 62 to 79 % of the flat roofs, vibration + moisture in all |
| 11 | `11_OtherModels` | Do other models recover more, and where does the prediction stop? | XGBoost 0.60 against 0.56 for the linear regression, with fewer zones in the right grade (65 % against 70 %); ridge, support vector regression and random forest 0.56. A measurement taken once per batten can reach 0.90 |
| 12 | `12_Cantilever` | Does the grade hold when a batten overhangs its support? | Overhang 0.75 m, back span 1.05 m: the original grade (C24) puts 17 of 53 battens over their limit, the predicted grade none (largest 98 % of the limit). At 0.80 m, the longest overhang that passes on paper, the predicted grade has 3 over. A cantilevered floor of 15 joists in Alpaca4d, overhang 0.60 to 0.80 m: tips over the limit 0, 1, 3, 5, 8 of 15 with the original grade and 0, 0, 0, 0, 1 with the predicted grade; Alpaca4d and the notebook agree within 1.4 % |

### `09_DesignCheck`

Each batten on edge as a beam, span 1.8 m, sent to the use its grade allows (shed roof under Oslo snow, sized for C14, battens 0.30 m apart; house floor, sized for C24, 0.60 m apart) and checked for deflection, bending and shear (G = E / 16), with the stiffness of its three zones from the bending test. Loads, limits and the formula, each with its source: `02-proposal/session-07/shed-and-floor.md` in the thesis folder (Eurocodes with Norway's national choices). Three outcomes per batten: over its limit, within its limit in the right use, within its limit but under-used. Step 12 counts the same outcomes in square metres: one batten carries span × spacing. Writes `csv/design_check_*.csv` and `plots/design/09_*.png`.

Checks of the calculation: `scripts/opensees_check.py` runs the sample beams of `csv/design_check_alpaca.csv` in OpenSees, the solver Alpaca4d uses (within 0.08 % of the notebook, `csv/design_check_opensees.csv`); `grasshopper/09_design_check_alpaca.gh` is one batten as an Alpaca4d model.

The counts are sensitive at the margin: shear deformation adds about 4.5 % to the deflection, and the floor's own weight (0.3 kN/m² from sourced layers, 0.4 before) changes it by about 5 %; with shear and 0.4 the counts were 24 over the limit for the original grade (C24) and 1 for vibration + moisture. `scripts/floor_bay_trial.py` is an earlier trial of load sharing between 6 battens tied by 22 mm boards (run without shear): tying them changes little.

### `10_Shed`

Places the battens in one building and solves it as a whole in OpenSees: a shed 1.8 m × 3.0 m, 6 floor joists (need C24), 11 rafters and 12 studs (need C14), 29 of the 53 battens, each with its stiffness from the bending test; 500 random placements per way of grading. The model is `scripts/shed_check.py`, which the notebook imports. Original grade (C24) (any batten anywhere): 3 % of the sheds pass, on average 2.3 of the 6 floor joists deflect over the limit. Vibration + moisture (graded C24 to the floor, graded C14 to roof and walls): every shed passes, the closest joist at 0.97 of the limit. Step 9 lets a floor on its own grow from 1 to 15 joists, 500 random floors per size: with original grade (C24) the share of floors with no joist over its limit falls from 61 % (1 joist) to 21 % (3), 4 % (6) and about 0 (10 and more); with vibration + moisture no floor has a joist over its limit up to 15 joists, where the battens graded C24 run out. Step 10 repeats the roof on five shed designs with the same rafter span and spacing (lean-to, long shed, double bay, open roof, gable roof at 27°), 500 placements each: Original grade (C24) passes in 79, 69, 68, 62 and 100 % of them, vibration + moisture in all (`csv/shed_designs.csv`). Writes `csv/shed_check_*.csv` and `plots/design/10_*.png`.

## Grasshopper files (Alpaca4d)

Each file has a note panel saying what it is, the inputs in panels, and a panel with the expected deflection of every member. Alpaca4d needs OpenSees (Alpaca4d ▸ Settings ▸ Set OpenSees Executable) and the Rhino document in metres. Without a license Alpaca4d solves models of up to 50 elements. In the file names, `stamp` is the original grade (C24).

| File | What |
|---|---|
| `grasshopper/09_design_check_alpaca.gh` | One batten (36) as a floor joist, stiffness from the bending test |
| `grasshopper/10_floor_stamp_beams_alpaca.gh` | A floor on its own, 12 joists, original grade (C24) |
| `grasshopper/10_floor_vibration_moisture_beams_alpaca.gh` | A floor on its own, 12 joists, vibration + moisture |
| `grasshopper/10_shed_stamp_alpaca.gh` | The typical shed, original grade (C24) |
| `grasshopper/10_shed_vibration_moisture_alpaca.gh` | The typical shed, vibration + moisture |

Expected values come from the same models solved in OpenSees: `csv/design_check_alpaca4d.csv`, `csv/shed_check_alpaca4d.csv`. Pictures from Rhino: `plots/design/09_alpaca_*.png` and `plots/design/10_alpaca_*.png`.

## Layout

| Folder | What |
|---|---|
| `notebooks/` | One notebook per question, numbered 00 to 12 |
| `scripts/` | `download_data.py` (data from Zenodo), `extract_profiles.py` (CT profiles → tables), `knot_map.py` (photo knot map from the CT faces), `opensees_check.py`, `shed_check.py`, `floor_bay_trial.py` (OpenSees models), `measurement_panel.py` (what each measurement gives, drawn for one batten → `plots/measurements/`), `draw_icons.py` and `export_diagrams.py` (diagrams) |
| `grasshopper/` | Alpaca4d models of the design check |
| `diagrams/` | The methods diagram: `methods_design.mmd` (Mermaid source) → `methods_design.png`, with one icon per box from `icons/`. Export: `python -I -X utf8 scripts/export_diagrams.py` (needs Node.js) |
| `data/` | Raw data, not in git (see `data/README.md`) |
| `csv/` | Tables the code writes |
| `results/` | Short markdown summaries |
| `plots/` | Figures, one subfolder per topic; file names start with the number of the notebook that writes them |

## Earlier work

The exploration that led here (two targets, whole-batten ablation, sections, rounds 2 and 3; the old notebooks 01 and 03 to 10) was removed from the working tree in December 2026, with the earlier Grasshopper files and diagram versions. It is in the history under the tag `exploration-archive`. One finding from it is still used: with two inputs and 53 battens a straight line does about as well as random forest or XGBoost, which `08_Checks` and `11_OtherModels` test on the current set-up. The notebooks were renumbered at the same time: the former `02`, `11` to `19` are now `01` to `10`.

## Data and credit

All measurements come from:

- Huber J.A.J., Svilans T., Kauniste M., Vonk N.H., Broman O., Tuhkanen E., Wuyts W., Just A., Tamke M., Ramsgaard Thomsen M. (2026). Comparative evaluation of non-destructive and CT-derived indicators for stiffness assessment of reclaimed Norway spruce timber. *Eur J Wood Wood Prod* 84:81. https://doi.org/10.1007/s00107-026-02433-1
- Dataset: https://doi.org/10.5281/zenodo.17682667 (CC BY 4.0). The tables in `csv/` are derived from it.
