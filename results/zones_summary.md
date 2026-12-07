# Bending zones on the CT profile · summary

Written by extract_profiles.py. Where Huber's 3 bending zones sit on the CT profile (not given in the dataset).

| | |
|---|---|
| Rule | zone 1 = 30–850 mm from the CT start · zone 2 = middle 810 mm · zone 3 = last 810 mm, ending 30 mm before the end |
| Match with Huber's CT zone means | 160 of 168 zones, largest difference 6.3e-16 (exact) |
| Filled here (no CT zone value in Huber's table) | 8 zones: pieces 7, 27, 38, 42 |
| Zones 1 and 2 overlap | in 50 of 56 pieces, by up to 300 mm |

## Zone order: CT vs bending test (53 valid pieces)

Inside each piece: zone value minus the piece mean, CT (flatwise) against the bending test. Chance for the weakest zone: 33 %.

| Pieces | Same order | Order reversed (zone 1 ↔ 3) |
|---|---|---|
| all (53) | r -0.03 · weakest zone the same in 28% | r 0.09 · weakest zone the same in 47% |
| bending zones differ ≥ 10% (31) | r -0.09 · weakest zone the same in 26% | r 0.10 · weakest zone the same in 45% |
| bending zones differ ≥ 20% (8) | r -0.32 · weakest zone the same in 0% | r 0.04 · weakest zone the same in 50% |

Spread inside a piece (max − min) ÷ mean: bending 13.7%, CT 7.6%.

Files: `zones_ct.csv` (one row per piece and zone: position, CT stiffness flatwise and on edge, weakest EI on edge, density, measured bending stiffness of the zone).
