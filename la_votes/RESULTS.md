# Los Angeles pilot: results

Follows `PLAN.md` (committed before the results). Run `prepare_precincts.py`, `build.py`, `analyse.py`.

## Outcome

**The voting part stops.** With controls, canopy is unrelated to support for the park tax beyond support for the
transit tax: -0.03 points per 10 points of canopy, 95% interval [-0.46, 0.40], 1,817 precincts. The interval rules out
the 1-point effect set in the plan.

| Outcome (points of yes share) | Canopy, no controls | Canopy, with controls |
|---|---|---|
| Measure A minus Measure M, 2016 (main) | -0.29 [-0.81, 0.23] | -0.03 [-0.46, 0.40] |
| Measure A, parks, 2016 | -5.84 [-7.19, -4.49] | -0.25 [-0.86, 0.37] |
| Measure M, transit, 2016 | -5.55 [-6.93, -4.17] | -0.22 [-0.92, 0.48] |
| Measure W, stormwater, 2018 | -4.49 [-5.93, -3.05] | 0.85 [0.21, 1.50] |

Without controls, places with less canopy vote more for all three taxes, transit included. The controls remove this.
Measure W turns positive with controls. It is a secondary outcome, below 1 point, and has no matching comparison tax,
so it is not treated as a finding.

**The 1930s part passes the written rule but does not hold up.** A nuisance in the 1939 form goes with -0.44
[-0.87, -0.01] on the main outcome. The hand reading found that the keywords also counted residents' occupations
("factory workers") and the Pacific Electric passenger line. Without those the estimate is 0.08 [-0.28, 0.44].
A recorded nuisance is unrelated to canopy today within the same grade: 0.0 points [-0.7, 0.6].

## Validation of the form coding

60 forms read by hand: agreement 90.0% (54 of 60), kappa 0.77, just at the 90% limit. All six errors were false
positives. The reader could see the automatic code, so the check was not blind.

## Corrections made after the first run

- Precinct boundaries come in five district maps. The first run kept only one part of precincts that appear in two maps,
  which shrank about 90 sampled precincts, some to slivers. Parts are now dissolved. First-run values with controls: main
  outcome 0.12 [-0.32, 0.56]; Measure W 0.26 [-0.31, 0.82]; nuisance on the main outcome -0.42 [-0.87, 0.04].
- The grade of a precinct is now the grade covering most of its graded area, as the plan says. The first run used the
  grade of the largest single area.
- The keyword counts for smoke and for industry quoted in `PLAN.md` are too high. The pattern "dust" matched "industry"
  and "factor" matched words such as "favorable factors". Smoke or odor appears in 5 of 416 forms, not 59.

## Limits

- NLCD canopy is low in these precincts (median 3.8%) and may miss small street trees, which would pull estimates to zero.
- Results describe places, not individual voters.
- The stricter nuisance coding was added after the results were seen.
