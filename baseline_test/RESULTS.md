# Result: housing age in the 1930s explains little of today's border gap

1,460 borders, 52 cities, cells within 100 m. Lower-graded minus higher-graded side; 95% city bootstrap.

| Outcome | Raw gap | At equal building age | Share left |
|---|---|---|---|
| Canopy (points), primary | -2.42 | -2.12 | 0.88 (0.74 to 0.98) |
| Impervious (points) | +3.42 | +3.04 | 0.89 (0.74 to 0.99) |
| Summer surface temperature (C) | +0.37 | +0.31 | 0.83 (0.66 to 0.95) |

By the rule in `PLAN.md`: canopy is mostly **not** explained by age. The 356 borders with an age gap of
3 years or less give the same answer (0.88, 0.91, 0.98), and so does the 300 m buffer.
At C/D borders alone the canopy gap is small: -1.00 raw, -0.80 at equal age. B/C: -3.16 and -2.99.

Step 1: same direction as Richmond Fed WP 22-09R (-1.19 canopy, -2.07 pervious) but larger here.
Different cities (only those with 1937-type forms) and a later release of the 2016 canopy layer.

## Exploratory, chosen after seeing the above

Family income on the same forms (1,422 borders): the lower-graded side had about 55% of the income of
the higher side. Share left at equal income **and** age, 100 m: canopy 0.62 (0.29 to 0.91), impervious
0.67 (0.36 to 0.91), temperature 0.54 (0.22 to 0.78). The 108 borders with income within 10% still show
canopy -1.94, impervious +2.97, temperature +0.38.

What is left is not shown to be an effect of the maps. Grades summarised things the forms measure
badly or not at all (lot size, street layout, parks, terrain).

Limits: age and income are appraisers' area-wide estimates, so noise makes the share left too high;
the text-to-number step was spot-checked; borders sharing an area are not independent (cities are
resampled whole); temperature is about 100 m native, so the 100 m gap is blurred.

Run from repo root after `land_improved/`: `build_gaps.py` once stops for lack of temperature files but
saves NLCD; then `add_temperature.py`, `build_gaps.py`, `analyse.py`, and with `PYTHONPATH=baseline_test`
`income.py` and `checks.py`.
