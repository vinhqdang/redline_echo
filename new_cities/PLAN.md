# Does the border gap shrink at equal 1930s income and housing age in cities not used before?

Written before any border gap was computed for these cities.

In 52 cities with 1937-layout forms, the canopy gap across grade borders at equal family income and housing age was 0.62
(0.29 to 0.91) of the raw gap. Income was added there after seeing results. This repeats the test, unchanged, on cities
with older-layout forms. Whole-area canopy in these cities has been seen (`tree_text/`); gaps at borders have not.

## Method, same as `baseline_test/`

Pairs of adjacent areas with different grades and a shared line of at least 100 m. Canopy (NLCD 2016) in cells within
100 m of the line. Gap: lower-graded minus higher-graded side, weight n1*n2/(n1+n2). Weighted regression of the gap on the
difference in log family income and in mean house age; the intercept over the raw gap is the share left.
95% intervals from resampling whole cities, 2,000 draws. Cities already used in the first test are left out.

Primary outcome: canopy. Secondary: summer surface temperature, if scenes can be read.

## Decision rule

The first result is **repeated** if, in the new cities alone, the raw canopy gap has an interval below zero, the share left
is at most 0.80, and the upper end of its interval is below 1. Otherwise it is not repeated, and the paper rests on the
tree descriptions only. The estimate from both sets of cities together is reported either way.

## What the answer could be used for

Grades are used to choose places for tree planting and to describe who lacks shade. So, for the 3,956 areas in
`tree_text/areas.csv`, also report (descriptive, no rule):

- the share of within-city variation in canopy that the four grades account for;
- of the areas in the lowest quarter of canopy in their city, the share graded D, and C or D;
- of the grade D areas, the share that is not in the lowest quarter;
- the same with areas counted by hectares.

## Limits known in advance

Income and age are appraisers' figures for whole areas. Noise in them makes the share left too high. What is left is not
shown to be an effect of the maps, and what goes is not shown to be free of them.
