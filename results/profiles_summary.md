# CT profiles · summary

Written by extract_profiles.py. Values from Huber's continuum model (CT), one section per 10 mm.

| | All 56 | Valid 53 |
|---|---|---|
| Sections kept | 12264 | 11648 |
| Trimmed at the ends, per piece | mean 29 mm, max 500 mm (piece 25) | mean 8 mm, max 120 mm |
| Thin sections kept inside (< 90% area) | 11 in 6 pieces | 6 in 4 pieces |
| Stiffness on edge, piece mean (GPa) | 10.03 (4.22–15.01) | 10.04 (4.22–15.01) |
| Weakest 5 % of a piece ÷ its mean | 0.76 (lowest 0.38) | 0.76 (lowest 0.38) |
| On edge ÷ flatwise, CM | 0.993 (0.905–1.099) | 0.994 (0.905–1.099) |
| On edge ÷ flatwise, FE (50 valid pieces) | | 1.176 (0.935–1.499) |

Files: `profiles_sections.csv` (one row per section: ID, x_m, area, density, E and EI on edge and flatwise, area_ratio, thin) · `profiles_pieces.csv` (one row per piece).
