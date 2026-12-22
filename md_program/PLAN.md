# Plan: where did the trees go under Maryland's law?

Written on 22 December 2026, before planting records were joined to eligibility, canopy, shade, income or heat. Seen so far: field names, counts and
tree totals by program, county, quarter and record type, and the counts of tracts by criterion on the official maps.

## Why

The rule comparison in `tree_law/` applies Maryland's tests to other states and says what a law could reach. A reviewer noted that its gain follows
largely from canopy predicting shade. The State publishes the planting records of the program itself and the eligibility maps in force. So the law can
be judged on what it did.

## Data

- **Plantings.** Public records of the Five Million Trees tracking tool. The program under Natural Resources 8-1911 is `cbt-urban` (Chesapeake
  Bay Trust, Urban Trees), 8,043 public records dated to June 2024. Records are used only as counts by area.
- **Eligibility.** Official tract map in force July 2021 to May 2024 (777 tracts, 2010 tracts, ACS 2015-2019), which names each tract's criteria.
  Housing projects are a separate point layer. Income and unemployment for tracts not on the map come from the same ACS release.
- **Need.** Tree Equity Score 2026 for Maryland: canopy, tree shade at 3 pm, surface temperature, low income, score. Block groups, 2020. Tract
  eligibility is given to a block group by its interior point. Saplings of 2022-2024 are too small to change these measures noticeably.
- Study area: block groups in census urban areas in Maryland. Ranks for canopy and shade are by residents within county (Baltimore City is one),
  because much of urban Maryland has no municipality.

## Questions and measures

1. **Does eligibility bring trees?** Regression discontinuity at the two numeric tests, on tracts. (a) Income at 75% of the State median, among tracts
   without high unemployment and not redlined; (b) unemployment at the State average, among tracts above the income line and not redlined. Outcomes:
   any program planting (main), program trees per 1,000 residents, planting sites per 1,000. Local linear, triangular weights, robust bias-corrected
   intervals (`rdrobust`, its default bandwidth); half and double the bandwidth. Balance at the cut-off: canopy, shade, low income, density.
   Placebo outcome: State voucher trees (Marylanders Plant Trees), which have no such test. Eligibility on the official map is checked against the
   running variables first.
2. **Within eligible land, do trees go where canopy is low?** Share of program trees and of planting sites in the quarter of the county's residents
   with least canopy, against the share of eligible residents living there (what planting in proportion to residents would give). Ratio above 1 means
   the program leans to low canopy. The same for tree shade, for low income with low shade (target residents as in `tree_law/`), and for heat.
   Main measure: canopy, trees. Because a few projects are very large, sites are always shown beside trees.
3. **What does the redlining test do in practice?** Tracts that qualify only through it: number, residents, trees per 1,000 against other eligible
   tracts, canopy, shade and low income.
4. **How much of the State's target group did the official map reach**, and what would the rules fixed earlier in `tree_law/` (canopy in lowest 50%
   or high unemployment; canopy in lowest 30% or housing project) and a canopy test alone at the size of the official map have reached here? No rule
   is chosen on Maryland data. Also: what share of the trees actually planted stood in places each rule would have made ineligible.
5. **Comparison with the voucher program**: the same ratio as in 2.

Intervals: 2,000 bootstrap draws of tracts (tracts carry the eligibility and nearly all of a project). Since projects can span tracts, also by county
for Baltimore City, Prince George's, Montgomery and the rest shown one by one.

## What would count

- The law steers trees if (1) shows a jump in any planting with an interval above zero in the pooled test (a and b stacked).
- It leaves shade to chance if the ratio in 2 has an interval that includes 1; it works against low canopy if the interval is below 1; and it does
  what a canopy test would do if the interval is above 1. Any of the three is reported as the main finding. No other outcome will be promoted after
  the fact.

## Known limits

Records cover 22,012 of the trees credited to the Trust, while the dashboard total through mid-2026 is 54,897, so later plantings are missing.
Reporting is by grantees and some points are addresses. Eligibility is by tract, so a planting near a line may be coded wrongly. Planting is not
survival. Large projects dominate tree counts.

## Added after the data were joined and before any result was computed

- The official map holds 777 shapes for 717 tracts; repeated shapes were merged.
- Modeled shade exists only for Baltimore City. Shade measures in 2 and the shade target in 4 therefore describe Baltimore City only. For the whole
  State, question 4 is also answered with heat: low-income residents of the hottest quarter of their county. Heat comes from satellites and is not
  derived from canopy.
