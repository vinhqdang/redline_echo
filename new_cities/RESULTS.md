# Border gap in new cities, and how well grades find low-canopy areas

Follows `PLAN.md` (committed first). Run `tree_text/forms.py` and `tree_text/build.py`, then `build.py` and `analyse.py`.

## The first result is repeated

Canopy gap across grade borders (points, lower minus higher grade), 95% interval from resampling cities:

| | Borders, cities | Raw gap | At equal income and age | Share left |
|---|---|---|---|---|
| **New cities (the test)** | 1,702, 54 | -1.43 [-1.75, -1.10] | -0.80 [-1.31, -0.24] | **0.56 [0.19, 0.85]** |
| First set | 1,422, 52 | -2.40 [-2.91, -1.92] | -1.48 [-2.34, -0.64] | 0.62 [0.29, 0.91] |
| Together | 3,124, 106 | -1.88 [-2.20, -1.58] | -1.14 [-1.61, -0.69] | 0.61 [0.40, 0.80] |

In the new cities the lower-graded side had 54% of the income of the higher side and houses 7.7 years older. About 40% of
the canopy gap across borders goes with income and housing age recorded when the maps were made. About 60% does not.

## Grades as a way to find places short of trees (3,956 areas, 113 cities)

| | By number of areas | By hectares |
|---|---|---|
| Within-city variation in canopy that grade accounts for | 34% | 43% |
| Lowest-canopy quarter of a city: graded D | 44% | 48% |
| Lowest-canopy quarter of a city: graded C or D | 86% | 93% |
| Grade D areas that are **not** in the lowest quarter | 55% | 54% |
| Grade D areas above their city's median canopy | 30% | 26% |

For comparison, 25% of all areas are D and 64% are C or D. Choosing D alone misses more than half of the areas shortest of
canopy, and more than half of what it picks is not among them.

The first row fits separate grade means in every city, which makes it too high where cities have few areas. With one set
of grade means for all cities it is 21% (27% by hectares).

## Limits

- Income and age are appraisers' figures for whole areas. Noise in them makes the share left too high.
- What is left is not shown to be an effect of the maps, and what goes is not shown to be free of them.
- Income and housing age may stand for other differences between the two sides.
- The targeting figures describe areas, not residents, and use canopy only.
