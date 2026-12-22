# Do areas described as having trees in the 1930s have more canopy today, within the same grade?

Last test of this direction. Written before any canopy figure was joined to the older-layout forms and before the
coding below was done.

Already seen: a crude, uncontrolled count on 1,486 areas with 1937-layout forms, near grade borders. Areas whose form
matched a tree keyword had about 4 (grade A) and 5 (grade B) points more canopy today. The older-layout forms
(56 cities, one shared with the 1937 layout) have not been compared with canopy at all. They are the fresh set.

## Sample

HOLC areas graded A-D, at least 5 hectares, with a 1937-layout or older-layout form and a boundary in Mapping Inequality.

## Exposure

Every form matching a wide list of tree words is read by hand, without seeing canopy, and given one code:

- 1: says trees or woods stand in the area ("wooded", "tree-lined streets", "shade trees");
- 2: landscaping only;
- 3: says trees are absent, few or small ("treeless");
- 0: place or street names, trees outside the area, other.

Exposure is code 1 against all other forms. 100 random forms without a match are read to see what the list misses.

## Outcome

Mean NLCD canopy 2016 over the whole area, in points.

## Main model

Least squares, one row per area, city-by-grade fixed effects, standard errors clustered by city.
Controls from the form: mean house age, log family income, share of land improved, log number of words.
Controls from maps: mean slope, elevation range, log distance to the centre of the city's graded areas, log area.
Areas missing any control are dropped.

## Decision rule

The direction continues only if both hold:

1. all forms together: estimate of at least 2 points and a 95% interval excluding zero;
2. the fresh set alone: estimate of at least 2 points.

Otherwise the direction stops.

## Extra checks, not used to decide

Fixed effects only; fresh set and 1937 set separately, with intervals; A-B and C-D separately; areas at least 60%
improved in the 1930s; today's canopy where the form says "treeless"; and a placebo exposure, whether the form mentions
schools, which should not go with canopy.

## Limits known in advance

A form that does not mention trees does not prove there were none. That pulls the estimate towards zero if it is random,
but can bias it either way if appraisers named trees mainly where they were pleasant. The result is persistence, not an
effect of the grade.
