# Results: Maryland's eligibility map and planting program

Follows `PLAN.md`. Order: `fetch.py`, `build.py`, `analyse.py`, `space.py`, `checks.py`, `figures.py`. Point records stay in `data/` (not in git).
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
