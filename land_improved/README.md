# Was the land already built up when HOLC graded it?

HOLC's 1937-type survey form has a "Percentage of land improved" field. Forms were downloaded for
152 of 314 mapped cities; 58 cities have this form type. The five New York boroughs are left out
because their forms put two numbers in one box. That leaves 1,615 areas in 53 cities.

| Grade | Areas | Mean % improved | Median | Under 50% improved |
|---|---|---|---|---|
| A | 195 | 54 | 55 | 72 (37%) |
| B | 439 | 68 | 80 | 104 (24%) |
| C | 628 | 66 | 75 | 165 (26%) |
| D | 353 | 66 | 75 | 101 (29%) |

B, C and D were about equally built up on average. Fishback et al. (Chicago Fed WP 2022-01, p. 15)
write that C and D areas "were by definition areas that were already built up"; these forms do not
fit that for a quarter or more of C and D areas.

Adjacent areas of different grade where both were at most 50% improved: B/C 71, C/D 60, A/B 37,
A/C 16, B/D 11, A/D 3, in 30 cities. Areas can appear in more than one pair.

Limits: the percentage is an appraiser's estimate; some D areas were rural or industrial; the
number parser was spot-checked, not checked in full; areas "within reach" were matched at about 50 m.

`map_years.csv` (city id, city, state, year, form id, has forms) is from the Mapping Inequality site;
150 of 314 cities have no exact year there (19XX).

Run from the repo root: `download_forms.py`, `tabulate_improved.py`, `adjacent_pairs.py`.
