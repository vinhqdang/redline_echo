# Plan: same-grade borders, written before any same-grade gap was computed

Question: how much of the canopy, impervious and heat gap at borders between different grades is what
income and housing-age differences produce at borders where the grade is the same on both sides?

Sample: adjacent areas in the same cities, same rules as before (no New York, shared border at least
100 m, both forms with age and income), now also A/A, B/B, C/C, D/D. NLCD 2016 and Landsat, 100 m.

Model: gap = b1 * (log income gap) + b2 * (age gap), **no intercept**, fitted on same-grade borders
only, weight n1*n2/(n1+n2). Without an intercept the fit does not depend on which side is called first.
b is then applied to different-grade borders:
  expected gap = b1 * mean income gap + b2 * mean age gap
  beyond baseline = raw gap - expected gap; share beyond = beyond / raw.
Intervals: bootstrap over cities, 2,000 draws, refitting everything.

Primary outcome canopy. Reading of share beyond, 95% interval:
entirely above 0.5 = grade borders carry mostly something other than recorded income and age;
entirely below 0.5 = mostly what income and age differences produce anyway; otherwise undecided.

Secondary: impervious, temperature, 300 m, by grade pair, adding percent improved and Black share.

Noise check: income and age are rough estimates, which shrinks b and inflates the share beyond. Report
the factor by which b would have to be too small for the expected gap to equal the raw gap.
A share beyond above 0.5 is not proof that the maps caused the gap.
