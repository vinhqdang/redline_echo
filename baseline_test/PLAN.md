# Plan, written before any outcome was joined to building age

Question: how much of today's canopy, imperviousness and heat gap across HOLC borders remains when the
two sides had housing of the same age when HOLC graded them?

Prior result (Conzelmann, Salazar-Miranda, Phan, Hoffman, Richmond Fed WP 22-09R): 100 m buffers, border
fixed effects, NLCD 2016. Lower-graded side: canopy -1.19 points, perviousness -2.07. On their
"idiosyncratic" borders: -0.63 and -0.87. Their propensity score uses Black share, ownership, rent,
value and foreign-born share, 1910-1930. It does not use housing age.

Sample: borders between adjacent areas of different grade where both HOLC forms give a mean building
age (`land_improved/`), shared border at least 100 m, no New York. NLCD 30 m cells within 100 m.

Border gap = mean on lower-graded side minus mean on higher-graded side, weight n1*n2/(n1+n2), which
is what a border fixed-effect regression uses. Intervals: bootstrap over cities, 2,000 draws.

1. Raw gap. Should be near the published -1.19 and -2.07; if it has the wrong sign or is under a third
   of that, stop and find out why.
2. Primary: regress the gap on the age gap (lower minus higher, years). Intercept / raw gap = share left.
3. Check: raw gap only where the age gap is at most 3 years, over the full raw gap.
4. Secondary: Landsat summer temperature; 300 m buffer; adding percent improved, Black share, grade pair.

Reading for canopy (primary outcome), share left from step 2:
95% interval entirely below 0.5 = mostly already there; entirely above 0.5 = mostly not explained by
age; otherwise undecided.

Limits known now: age is an appraiser's area-wide average, not measured at the border. That noise pulls
the age slope toward zero, so the share left is likely overstated.
