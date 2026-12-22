# Result: the undeveloped-pair test failed step 1

Outcomes (year built, lot size) were not opened. The rule in `PLAN.md` was applied as written.

Both sides at most 50% improved; difference is lower grade minus higher grade.

| Item | B/C (71 pairs) | p | C/D (59 pairs) | p |
|---|---|---|---|---|
| Building age (years) | **+4.5** (0.88 SD, n=64) | <0.001 | **+6.8** (0.97 SD, n=44) | <0.001 |
| Slope (points of %) | +0.2 | 0.71 | +0.9 (0.13 SD) | 0.049 |
| Distance to rail (m) | -31 | 0.19 | -89 (0.06 SD) | <0.001 |
| Within 200 m of rail | +2 pts | 0.29 | +7 pts (0.26 SD) | 0.054 |
| Elevation, distance to downtown, % improved | no clear gap | >0.13 | no clear gap | >0.59 |
| Black share (not pass/fail) | +0.2 pts | 0.12 | +5.3 pts (n=43) | 0.005 |

Only building age fails the rule. Pairs with an age gap of 3 years or less and the same Black share:
26 B/C and 3 C/D, too few for C/D.

Exploratory, all borders where both forms give an age (`baseline_gaps.py`): the lower-graded side was
already older by 6.5 years at B/C (576 borders) and 5.9 years at C/D (473 borders).

Limits: one of the 60 C/D pairs dropped out because its shared border was under 100 m or its zone too
small. SDs mix cities, which makes standardised gaps in elevation and distance look small. Age is an
appraiser's estimate. Borders that share an area are not independent, so pair-level p-values are too small.
