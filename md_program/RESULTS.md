# Results: Maryland's eligibility map and planting program

Follows `PLAN.md`. Order: `fetch.py`, `build.py`, `analyse.py`, `space.py`, `checks.py`, `housing.py`, `names.py`, `figures.py`, `efficiency.py` (`ways.py` holds what the comparisons share). Point records stay in `data/` (not in git).
Records are only read: the State's service would also accept edits.

**Corrections.** 18 program records entered twice (693 trees) are now dropped. Surface temperature is relative to each urban area, so results on
"the hottest quarter of the State" were withdrawn. The State's list of open sites covers its 2026 map only; the earlier claim that space explains
the low number of trees in hot places was wrong and is withdrawn (rank correlation of listed acres and trees: -0.12).
The first version counted whole tracts as redlined; the State makes only the D-graded land eligible, so eligibility now follows the map's shapes.
The first comparison also set the law's tracts against rankings of block groups with newer income data; the main comparison now ranks tracts on
the State's own 2015-2019 incomes.

| Planned question | Result |
|---|---|
| Any planting jumps at the thresholds (main) | +12.8 points [-1.9, 28.3]: not shown |
| Trees against residents, least canopy quarter (main) | 0.70 [0.46, 1.03]: inconclusive |
| Hottest quarter (secondary) | 0.62 [0.41, 0.90]; from the Washington side |
| Redlining only | 40,000 residents, average tract median income $98,000, 20 program trees |

Found later (`checks.csv`), whole tracts at the size of the 2021 map (48.3% of residents):

| | Low-income, hottest quarter | All low-income | All, hottest quarter |
|---|---|---|---|
| Map 2021 | 70.5 | 64.7 | 58.8 |
| Tree Equity Score 2026 | 83.5 | 60.5 | 80.5 |
| Low canopy | 87.5 | 57.2 | 85.9 |
| Low income | 80.5 | 66.2 | 72.2 |
| Mean rank of low income and low canopy | 89.7 | 64.2 | 84.6 |

Ahead of the map in hot places, level with it on all low-income residents; ahead of Tree Equity Score on all three. Ranks within counties move
eligibility out of Baltimore City (88% to 48% of residents); State ranks do not, but then the lead over Tree Equity Score is clear only for all
low-income residents.

In 51 other urban areas (`tree_law/transfer.py`, written before its first run, corrected afterwards as said in its header): with tracts, ahead of
Maryland's tests on four of five measures and level on one; ahead of Tree Equity Score on three and level on two. The criterion set beforehand
(three of three against both) was not met: in the first run, with block groups, 3 of 3 and 2 of 3; with tracts, 2 of 3 and 1 of 3.

**What counts as hot.** The numbers above define the hottest quarter within counties, as planned. Within urban areas or over the State the map reaches
77-78% of low-income residents of hot places and the lead of the ranking is 7.6 to 14.7 points, above zero in all nine combinations of units
(`checks.csv`, "units"). The lead over Tree Equity Score is above zero in seven of nine.

**A version with thresholds** (tried last, not tested elsewhere): the law's tests with unemployment at 1.5 times the lowest qualifying rate, or the
least canopy quarter of tracts, covers 46% of residents and reaches 11.8 points more low-income residents of hot places than the map.

**The fourth test** (`housing.py`, `housing.csv`). The tract map leaves out housing projects, which the State shows as points. An earlier version of the
paper tested federal public housing only and called the omission small; that was wrong. With the State's 836 multifamily sites as well, land within
250 / 500 m raises the map's reach among low-income residents of hot places from 70.5 to 73.2 / 77.6% and the size from 48.3 to 49.9 / 53.1%.

**Same share per county** (added last). If every county keeps its share of eligible residents, the equal-weight ranking leads the map by 10.7 to 18.3
points among low-income residents of hot places (three definitions of hot, with and without housing), and by 3.5 to 4.0 among all low-income residents;
Tree Equity Score by 3.4 to 4.6 and about 3. Baltimore City keeps 93% of its low-income residents eligible (map: 95%). In the 51 other urban areas the
same version is ahead of Maryland's tests on five of five measures; against Tree Equity Score ahead on three, level on one, behind on one. In Maryland
740,000 residents would lose eligibility and as many gain it (14% of urban residents, 29% of those eligible now): 16% of those who lose and 23% of those
who gain have low incomes, so about 121,000 low-income residents lose and 168,000 gain.

**Planned rates.** The plan named trees and sites per 1,000 residents. On that scale no jump is clear (2.9 [-5.8, 11.2]; 0.9 [-0.3, 1.9]). The inverse
hyperbolic sine, on which both rise, was not planned.

Counting whole tracts only, never above a county's total, the same-share version covers 47.3% of residents; the lead in hot places stays (17.2 [12.4,
22.2]) but the gain among all low-income residents is unclear (3.0 [-0.2, 6.0]). The paper says so.

**Efficiency and neighboring tracts** (`efficiency.py`, `efficiency.csv`, added on 30 December 2026, after all other results). Low-income residents are 29.7%
of those eligible on the map, 29.5% under the equal-weight ranking and 31.5% with county shares kept (22.2% of all urban residents). With bootstrap draws of
square blocks of 5, 10 and 20 km in place of tracts, the lead of the same-share version over the map in hot places stays above zero in all three definitions of
hot. Its gain among all low-income residents does not at 10 km (4.0 [-0.5, 8.4]). The ranking without fixed shares is no longer clearly ahead of the map where
hot places are defined within urban areas or the State. These intervals were computed only for the map as drawn, without housing projects.

## Revision (30 December 2026)

Follows `PLAN_revision.md`, pushed before the results. Order: `landsat.py`, `blocks.py`, `revision.py`, `rd_full.py`, `figures.py`; new urban areas in `tree_law/newareas.py`. The rule is the mean rank of low income and low
canopy with every county (or municipality) keeping its share of eligible residents. Inputs besides those of `fetch.py`: ACS 2015-2019 table C17002, NLCD canopy 2016 and 2019, 2020 census blocks, 2019 tract and 2020 block group
shapes, the national tract gazetteer (`data/gaz_tracts.txt`), and for the new areas the files named in `newareas.py`.

| Question | Result (points, 95% interval) |
|---|---|
| 600 new urban areas, low-income in hot places (test) | +9.0 [7.7, 10.4]: met |
| The same without five areas partly in Maryland | +8.9 [7.7, 10.4] |
| The same, all low-income (test: not worse) | +0.2 [-0.1, 0.6]: met, a small loss not excluded |
| Areas ahead, level, behind | 60%, 21%, 19%; median lead 3.1 |
| Maryland, nothing observed after 2020 (test) | +14.3 [10.7, 18.2]; 10 km blocks [9.2, 21.0]: met |
| The same, all low-income | +2.6 [-0.4, 5.5]: unclear |
| Against the 2026 map (not in the plan) | +14.3 [10.0, 18.7] |
| Canopy added to income | +6.1 [3.1, 9.0] in hot places, -2.3 [-4.5, 0.0] for all low-income |
| Income and heat in place of income and canopy | no clear difference on the other heat measure |
| Tracts chosen anew, income error, 10 km blocks | +16.9 [10.9, 23.1] |
| Residents by census block | +18.5 [13.7, 23.4] |
| Equal land in place of equal residents | +21.7 [17.1, 26.5], 55.4% of residents eligible |
| Exchange only tracts whose mean ranks differ by over 0.20 | +15.8 [11.6, 20.1]; 8.8% of residents lose eligibility in place of 14.0% |
| Same result of the law's numeric tests in 95% of draws of survey error | 40% of residents |

The discontinuity design has unbalanced covariates (low income, density) and is no longer given weight.

**Partial exchange** (`PLAN_exchange.md`). Exchanging only tracts whose mean ranks differ by over 0.20 in the 600 new areas: +7.8 [6.8, 8.9], 87% of the full lead (criterion met), 7.9% of residents lose
eligibility in place of 13.8%, all low-income +1.3 [1.0, 1.6]. Stopping at 0.05 was not better than full replacement in hot places (-0.2 [-0.3, 0.0], criterion not met); in Maryland +0.8 [-0.6, 2.2].
The best possible reach in Maryland, 95.4%, needs at least 13.0% of residents to lose eligibility.

**Corrections.** The first run of the new areas kept Washington in by mistake (601 areas, +9.2) and missed public housing in Connecticut; census blocks outside the urban areas were counted; five tracts in the
historical comparison were ranked on newer low income (no effect).

**Added after these results.** Share of the full gain kept at a gap of 0.20: Maryland 86% [74, 100], new areas 87% [83, 91]; above three quarters of the full gain by 2.1 [-0.1, 4.2] and 1.1 [0.7, 1.4] points.
Low-income residents outside hot places lose reach: full rule -3.3 [-6.9, 0.2] points in Maryland, -3.5 [-4.2, -2.9] in the new areas; gap 0.20 -1.1 [-3.3, 1.2] and -1.5 [-1.9, -1.1].
Exchanges down to a gap of zero differ from full replacement only through ties and the partly chosen last tract.
