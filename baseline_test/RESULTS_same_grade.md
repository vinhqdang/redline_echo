# Result: same-grade borders — undecided

568 same-grade and 1,421 different-grade borders, 52 cities, 100 m. Slopes on income and age gaps come from
same-grade borders only, then predict the different-grade gap. 95% city bootstrap.

| Outcome | Raw gap | Expected from income and age | Share beyond |
|---|---|---|---|
| Canopy (points), primary | -2.40 | -0.38 (-1.35 to +0.45) | 0.84 (0.40 to 1.17) |
| Impervious (points) | +3.41 | +0.83 (-0.28 to +2.10) | 0.76 (0.36 to 1.08) |
| Temperature (C) | +0.37 | +0.09 (-0.01 to +0.19) | 0.76 (0.46 to 1.03) |

By the rule in `PLAN_same_grade.md` canopy is **undecided**: the interval crosses 0.5.
At 300 m the canopy share is 0.64 (0.38 to 0.85), also undecided.

## Why the 0.84 should not be used (exploratory, `noise.py`)

Income gaps are almost as wide at same-grade borders (sd 0.63) as at different-grade ones (0.67), and
the income gap correlates only about 0.5 with the house-price gap on the same forms. Noise shrinks the
slopes and inflates the share beyond. Using price as a second reading (527 / 1,297 borders), canopy, 100 m:

| Status measure | Share beyond |
|---|---|
| Price, plain | 0.54 (0.12 to 0.85) |
| Income, corrected with price | 0.25 (-0.57 to 0.78) |
| Price, corrected with income | 0.52 (-0.14 to 1.16) |

So the answer moves from "mostly beyond" to "mostly baseline" with the measure used, and no version is
precise. The correction assumes errors in income and price are unrelated; the same appraiser wrote
both, so it may be incomplete.

Run from repo root with `PYTHONPATH=baseline_test`: `same_grade_build.py`, `same_grade.py`, `noise.py`.
