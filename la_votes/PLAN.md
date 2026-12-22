# Los Angeles pilot: 1930s descriptions, today's canopy, and votes for park and stormwater taxes

Written before any relation between votes and canopy, grade or form text was looked at.
Known when writing: countywide totals (Measure A 74.9% yes, Measure W 69.5% yes), number of precincts,
and how often the Los Angeles forms mention trees (17 of 416), smoke or odor (59), flood or low land (80),
industry or rail (145), by a crude keyword count.

## Questions

1. Did precincts with less tree canopy give more or less support to the 2016 park tax (Measure A),
   beyond their general support for local taxes?
2. Among areas with the same 1930s grade, did areas whose form recorded a nuisance (industry, rail, smoke,
   odor, flooding, low land) vote differently, and do they have less canopy today?

These are associations between places. They do not show that trees change votes, and they do not describe
individual voters.

## Data

- Votes by precinct, Los Angeles County Registrar: Measure A, Measure M (transit sales tax, same ballot) and
  president, November 2016; Measure W (stormwater parcel tax), November 2018.
- Precinct boundaries for each election (Registrar map layers), joined on precinct code.
- Tree canopy 2016 (NLCD, 30 m), mean over the precinct.
- ACS 2012-2016 block groups, area-weighted to precincts.
- HOLC areas and forms (Mapping Inequality), Los Angeles, 1939.

Sample: precincts with at least 50% of their area inside HOLC-graded areas and at least 100 votes on the measure.
A precinct takes the grade and form covering most of its graded area.

## Outcomes

- **Main:** Measure A yes share minus Measure M yes share, in points. Both were on the same ballot and both raise a
  local tax, so the difference removes much of a precinct's general taste for local taxes.
- Secondary: Measure A yes share; Measure W yes share (2018 boundaries).
- Comparison: Measure M yes share, which has no direct link to trees.

## Models

Least squares weighted by votes cast, with municipality fixed effects (City of Los Angeles is one municipality).
Standard errors clustered on 5 km grid cells.

Controls: log median household income, shares Black, Hispanic, Asian, share owner-occupied, share with a bachelor's
degree, share aged 65 and over, population density (log), share of housing units in one-unit detached buildings,
Clinton share of the two-party vote.

- M1: outcome on canopy (per 10 points), no controls except municipality.
- M2: M1 plus controls. **This is the main estimate.**
- M3: outcome on nuisance recorded in the 1939 form, grade fixed effects, with and without the controls.
- M4: canopy on nuisance recorded, grade fixed effects, with and without the controls.

Form text is coded by keywords after removing negated phrases ("no industry", "free from flood"). A random 60 forms are
read by hand; the coding is used only if agreement is at least 90% and kappa at least 0.6.

## Decision rule

The voting part continues only if, in M2 for the main outcome, the 95% interval for canopy excludes zero **and** the
estimate is at least 1 point per 10 points of canopy in size, **and** Measure W has the same sign.
If canopy predicts Measure A only through general tax support (it predicts M as strongly and the difference is under
1 point), the voting part stops.

The 1930s part in Los Angeles continues only if the nuisance coefficient in M3 or M4 with controls has a 95% interval
excluding zero.

No other outcome, buffer, cut-off or control set will replace the main one after results are seen. Extra checks are
reported as extra checks.

## Known limits

- Area weighting of census data adds error to the controls.
- Canopy goes with wealth; leftover differences in wealth can remain after the controls.
- Measure M differs from Measure A in more than its subject: a sales tax against a parcel tax, which owners pay directly.
- A form that does not mention a nuisance does not prove there was none.
