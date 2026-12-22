# Results: Maryland's planting program

Follows `PLAN.md`. Order: `fetch.py`, `build.py`, `analyse.py`, `space.py`, `checks.py`, `figures.py`. Point records stay in `data/` (not in git);
only counts by area are kept here. Records are read, never written: the State's service would also accept edits.

| Planned question | Result |
|---|---|
| Does eligibility bring trees? Any planting (main) | +12.8 points [-1.9, 28.3]: **not shown** |
| Trees per 1,000 (asinh) | +0.49 [0.07, 0.91]; vouchers 0.01 [-0.45, 0.36]; low income and density also differ at the lines |
| Least canopy quarter, trees against residents (main) | 0.72 [0.47, 1.05]: no lean to low canopy; interval includes 1 |
| Hottest quarter | 0.65 [0.42, 0.95] |
| Redlining only | 23 tracts, 67,000 residents, 11% canopy, 27 trees |
| Official map, low-income residents of the hottest quarter | 71.2%; canopy alone at the same size 95.1% (+23.9 [18.8, 29.3]) |

Thought of later (`checks.csv`): against listed planting space the hottest quarter got 1.6 times its share [1.0, 2.5], so lack of room explains the
low number per resident. Canopy leads Tree Equity Score 2026 by 7.5 points [4.8, 10.3] and low income by 6.3 [3.6, 8.9]. With statewide ranks the lead
over the map is 18.5 [14.5, 23.1]. 46% of eligible residents qualify through unemployment alone.
