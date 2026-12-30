# Plan for the partial exchange, and a correction to the sample of new areas

Written on 30 December 2026 and pushed before any of the results below was computed. `PLAN_revision.md` is left as it was.

**Known when this was written.** In Maryland, stopping the exchanges at a small gap in mean rank (0.05) reached slightly more low-income residents of
hot places than the full replacement (89.6% against 88.8%) with fewer residents losing eligibility. A gap of 0.20 kept 86% of the lead. No exchange has
been run in the new urban areas. The full rule has: its lead there was 9.2 points.

## Correction

Part A of `PLAN_revision.md` leaves out the Washington and Baltimore areas. The code looked for "Washington, DC"; the source writes
"Washington--Arlington, DC--VA--MD", so that area stayed in. The planned sample is now drawn as written. Five more areas lie partly or wholly in Maryland,
and their Maryland block groups were part of the study in which the rule was developed. The plan did not exclude them. Results are given for:

1. the planned sample, corrected (Washington out): this carries the criteria of part A, which do not change;
2. a strict sample without any urban area that has a block group in Maryland, by block group code and not by name; the code stops if a block group of
   the Maryland data is in it.

## Test of the partial exchange in the new areas

Sample 1; municipalities in place of counties; exchanges as in `revision.py` (worst-ranked eligible tract against best-ranked other tract, until their mean
ranks differ by no more than the gap). Gaps 0, 0.05, 0.10, 0.20, 0.30, 0.40. 5,000 draws of urban areas. Same outcomes as part A.

- **Partial change keeps most of the gain**: at a gap of 0.20 the lead over the tests among low-income residents of hot places has an interval above zero and is
  at least three quarters of the lead of the full replacement.
- **The last exchanges do harm**: at a gap of 0.05 reach among low-income residents of hot places is above that of the full replacement, interval of the
  difference above zero. If the interval includes zero the Maryland result is reported as not confirmed.

Sample 2 is reported beside it. For Maryland the paired differences between gaps are reported with draws of tracts and of 10 km blocks, also with the data
from before the map; these are descriptions, since the pattern was first seen there.

## Checks

- Historical comparison: tracts without a median income are ranked on low income in 2015-2019, not 2020-2024; also without these tracts.
- Ties: in the new areas equal values were ranked in order of block group code, in Maryland they share a middle rank. Both ways are reported.
- Linear program: after the highest reach is found, the fewest residents who lose eligibility for that reach, and then the highest reach among all low-income residents.
