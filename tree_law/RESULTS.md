# Results: eligibility rules for tree planting

Follows `PLAN.md` and its amendment. Locked areas: 26 urban areas, 77 municipalities, 26.8 million residents. Order of runs: `build.py`,
`analyse.py design`, `analyse.py locked`, `checks.py`, `splits.py`, `figures.py`; `score_choice.py` is the cross-validation behind the score.

| Test (locked areas) | Result | Held? |
|---|---|---|
| 1. Rule chosen at the size of the Maryland rule | reach 96.0 against 80.6: +15.4 [10.4, 23.9]; size -2.0 [-5.8, 4.0] | yes |
| 2. First score against Tree Equity Score 2026, top 20% | +6.2 [-0.6, 10.5] | **no** |
| 3. Dropping the redlining clause costs under 3 points | 2.0 [1.2, 3.0] | yes, but see below |
| 1b. Short rule: similar reach, fewer eligible | reach +0.3 [-6.8, 12.8]; size -34.2 [-38.6, -28.0] | yes, but see below |
| 2b. Expected need above every comparator, top 20% | Tree Equity Score +11.2 [3.6, 16.1]; low canopy +6.5 [4.2, 8.3]; others larger | yes |

## What an independent audit changed

- **Test 1 is the solid result.** In 500 other draws of the design areas the gain was never under 10.9 points, and the chosen rule asked about
  trees every time. It asked about grade D (or C and D) in 8%. It kept to the size limit of the plan in 91%.
- **Test 1b is weaker than it looks.** It held in 71% of the draws. The interval does not exclude a loss of over 3 points. The short rule covers 36%
  of all low-income residents (Maryland rule 79%) and does worse on heat (61 against 83).
- **Test 3 depends on coding.** With D counted from 10% of a block group, or with any overlap, the clause adds 3.3 or 4.3 points, over the limit.
  It is slightly better than chance in every coding (0.5 points [0.0, 1.1] in the main one). Grades add nothing to canopy rank for finding low shade (area under the curve 0.880 both ways).
- **Test 2b does not need the fitted curve.** Low income within the lowest quarter of canopy gives 67.4 against 67.9. Tree Equity Score is ahead on
  canopy gap (46 against 42) and level on total shade. Expected need is ahead on heat (54 against 40).
- `PLAN.md` says canopy comes only from Google imagery. That is wrong: 15% of block groups in locked areas use local or federal products. With Google only, test 1 gives +13.6 [9.1, 22.9].
- Where canopy and shade disagree (rank correlation 0.6 or less), all gains are smaller.
