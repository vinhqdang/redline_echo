# Results: Maryland's eligibility map and planting program

Follows `PLAN.md`. Order: `fetch.py`, `build.py`, `analyse.py`, `space.py`, `checks.py`, `figures.py`. Point records stay in `data/` (not in git).
Records are only read: the State's service would also accept edits.

**Corrections.** 18 program records entered twice (693 trees) are now dropped. Surface temperature is relative to each urban area, so results on
"the hottest quarter of the State" were withdrawn. The State's list of open sites covers its 2026 map only; the earlier claim that space explains
the low number of trees in hot places was wrong and is withdrawn (rank correlation of listed acres and trees: -0.12).

| Planned question | Result |
|---|---|
| Any planting jumps at the thresholds (main) | +12.8 points [-1.9, 28.3]: not shown |
| Trees against residents, least canopy quarter (main) | 0.69 [0.45, 1.01]: inconclusive |
| Hottest quarter (secondary) | 0.62 [0.41, 0.91]; from the Washington side |
| Redlining only | 23 tracts, 67,000 residents, median income near $103,000, 27 program trees |

Found later (`checks.csv`), at the size of the 2021 map (50% of residents):

| | Low-income, hottest quarter | All low-income | All, hottest quarter |
|---|---|---|---|
| Map 2021 | 71.2 | 66.2 | 59.7 |
| Tree Equity Score 2026 | 87.6 | 61.3 | 86.1 |
| Low canopy | 95.1 | 59.4 | 95.2 |
| Low income | 88.8 | 78.3 | 71.0 |
| Mean rank of low income and low canopy | 97.6 | 72.9 | 91.6 |

The mean rank was then tested unchanged in 51 other urban areas (`tree_law/transfer.py`, written before it was run): ahead of Maryland's tests
on five of five measures, ahead of Tree Equity Score on four, level on one. By its own criterion (three of three against both) it passed
against Maryland's tests and missed by one against Tree Equity Score.
