# Plan for the revision

Written on 30 December 2026 and pushed before any of the results below was computed. It answers a critical reading of the manuscript. Two tests use
data no earlier analysis here has touched; the rest are sensitivity checks and are reported whatever they show. The rule is frozen as it stood in
commit 901435e: tracts ranked by the mean of two ranks, low median household income and low canopy, equal weights, ranks weighted by residents.

## A. Urban areas not used before (test)

- **Places.** All municipalities with at least 20 block groups with canopy, heat and income data in Tree Equity Score 2026, in the 50 States, in urban
  areas that do not appear in `tree_law/blockgroups.csv` (the 52 used so far), and not in the Washington or Baltimore areas.
- **Baseline.** Maryland's tests: tract median household income at or below 75% of the state median, tract unemployment above the state rate
  (ACS 2018-2022, 2020 tracts), or a federal public housing development in the block group. Redlining is left out, since most of these places have no
  HOLC map; the few that have one were too small for the earlier study. This is stated in the paper.
- **Rule.** Each municipality keeps the share of residents it has under the baseline; tracts (parts within the municipality) are taken in order of
  the equal-weight rank, the last one in part.
- **Outcomes.** Reach among (1) low-income residents of the hottest quarter of the municipality's residents, main; (2) all low-income residents.
- **Criterion.** The rule transfers if (1) is above the baseline with a 95% interval above zero, and (2) is not below it (interval not wholly below zero).
  Against Tree Equity Score, selected in the same way, the same two outcomes are reported; no criterion is set.
- **Intervals.** 5,000 bootstrap draws of urban areas. Also: median and quartiles over urban areas, and the share of urban areas with a lead above zero.

## B. Maryland with information from before the map (test)

- **Canopy**: NLCD tree canopy cover 2019 (USDA Forest Service, 30 m, version 2021-4; imagery of 2019, processed later). **Heat**: Landsat 8 Collection 2
  surface temperature, median of cloud-free June-August scenes of 2018-2020, in degrees C, absolute. **Low income**: ACS 2015-2019, residents below 200% of
  the poverty line by 2010 tract. **Ranking income**: ACS 2015-2019 medians, as before. Nothing later than 2020 enters the ranking or the outcome.
- **Outcome**: low-income residents of the hottest quarter, hot places within counties (main) and, with absolute temperature, over the State.
- **Criterion**: the version with county shares kept leads the 2021 map with an interval above zero (tract draws and 10 km blocks both reported).
- Not fresh places: these are the same tracts. It tests whether the result depends on later or on one supplier's data.

## C. What each part of the rule adds

All with county shares kept, so that only the order of tracts differs: income or unemployment (the lower of the two ranks, the form of the law);
mean of income and unemployment; income; canopy; heat; income or canopy; income and canopy; income and heat; income, canopy and unemployment.
Heat used for ranking is that of 2018-2020; places are judged on the heat of 2024-2026 and the reverse, so that no measure is judged on itself.

## D. Uncertainty of the choice itself

Draws in which tract incomes vary with their published margins of error, blocks of land are resampled, county quotas are recomputed and tracts chosen
anew. Share of residents whose eligibility is the same in at least 95% of the draws of income. Correlogram of the measures, to set the block size.

## E. Residents within partly eligible block groups

2020 census block populations in place of area shares, for the map, for the redlining-only land and for the match of 2020 block groups to 2010 tracts.

## F. Gain and disruption

With county shares kept: the best possible reach for a given number of residents who change eligibility (linear program, uses the outcome, an upper
bound), the same with no net loss of low-income residents, and a usable rule that swaps the worst-ranked eligible tracts for the best-ranked others.

## G. Other

Program trees by number of legal tests met (the 2023 request for proposals gives 10 points for each test beyond the first). Equal eligible land area in
place of equal residents. Results of each of the 51 urban areas. Full report of the regression discontinuity in the supplement.
