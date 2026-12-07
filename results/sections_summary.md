# 0.8 m sections on the CT profile · summary

Written by extract_profiles.py. Whole 0.8 m sections, centred on the trimmed CT profile; target = CT stiffness on edge; pass/fail at C24 (11 GPa, EN 338).

| | Valid pieces |
|---|---|
| Pieces · sections | 53 · 112 (47 pieces × 2, 6 pieces × 3) |
| Pieces too short for one section | 0 |
| Section stiffness on edge (GPa) | mean 10.11, 4.11–15.06 |
| Pass C24 | 44 of 112 (39%) |
| Pieces with sections on both sides of C24 | 4 |
| Share of the section variance inside pieces | 3% |
| Sections with thin 10 mm slices inside (< 90% area) | 3 |

## Offcuts: was the better timber left out?

| Check | Value |
|---|---|
| Offcut, total | 26.9 m of 116.5 m CT length (23%); per piece median 0.56 m |
| Mean stiffness, kept vs offcut (GPa) | 10.17 vs 9.59 |
| Offcut stiffer than the kept part of its piece | 10 of 53 pieces |
| Offcut stiffer than the weakest kept section | 17 of 53 pieces |
| Best placement (needs the CT): gain in the weakest section | median 0.12 GPa (1.5%), at most 0.82 |
| Pass C24: centred vs best placement | 44 vs 47 of 112; 3 pieces change |

Centred is a fixed rule: choosing the best placement would need the CT, which the cheap measurements are meant to replace.

Files: `sections_ct.csv` (one row per piece and section: position, CT stiffness on edge and flatwise, weakest EI on edge, density, thin slices, passes C24).
