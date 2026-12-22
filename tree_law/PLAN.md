# What should the law say? Eligibility rules for public tree planting, with and without the redlining test

Written before any rule was compared with any outcome. Data were only opened to read field names and one example row.

## Question

Maryland law (Natural Resources 8-1911) pays for trees in an urban area that meets any one of four tests: graded D by HOLC,
unemployment above the State rate, household income at or below 75% of the State median, or a housing project. None of the
tests asks how many trees the place has. If other cities with HOLC maps used this rule, would it reach low-income residents who live without
tree shade? Which short rule, written in the same kind of legal clauses, reaches more of them without making more people
eligible? Is the redlining clause ever part of it?

## Places

Block groups (2020) in Tree Equity Score 2026 (released 7 December 2026), in municipalities that overlap HOLC-graded land,
have at least 20 block groups, and have modelled shade (101 largest urban areas). Whole municipality, graded or not.

## Outcome, measured separately from everything a rule may use

Target residents: people below 200% of the poverty line living in a block group in the lowest quarter of residents of its
municipality for **tree shade at 3 p.m.** (UCLA, lidar, `_veg1500`). Rules may use canopy only from aerial imagery (Google).

Reach = share of target residents who live in eligible block groups. Size = share of all residents who are eligible.

## Clauses a rule may use

- H: at least half the block group is in HOLC grade D. H2: grade C or D.
- I: tract median household income at or below 60, 75 or 90% of the State median.
- U: tract unemployment above 1, 1.25 or 1.5 times the State rate.
- P: contains a public housing development (HUD).
- T: canopy in the lowest 20, 30, 40 or 50% of residents of the municipality; or canopy below 40, 60 or 80% of its Tree Equity goal.
- E: EPA disadvantaged community. S: CDC social vulnerability at or above 0.75 nationally.

Rules: one, two or three clauses joined by AND / OR in every grouping. All are tried.

## Split

Urban areas are ordered by population, taken in pairs, and one of each pair is drawn at random (seed 20261222) for **design**.
The others are **locked**. Rules and cut-offs are chosen in design areas only. Locked areas are opened once.

Chosen rule: largest reach in design areas among rules whose size is no larger than that of the Maryland rule in design areas.
Among rules within 1 point of the best, the one with fewest clauses.

## Tests in locked areas (residents pooled; 95% interval from resampling urban areas, 5,000 draws)

1. Chosen rule minus Maryland rule: reach, and size.
2. Ranking at equal size. Each municipality may make 20% of residents eligible. Score: share below 200% of poverty times
   the shortfall of canopy from the municipality's highest-canopy decile, set at zero if none. Compared with Tree Equity
   Score 2026, social vulnerability, low income alone, low canopy alone, HOLC grade (D first, then C, B, A, ungraded; ties
   by low income). Also at 10 and 30%.
3. What the redlining clause adds: Maryland rule with and without H; best rule of the same size with H forced in.

## Decision rule

Strong result only if all three hold in locked areas:

1. reach is at least 10 points higher than the Maryland rule, interval above zero, and size is no more than 1 point larger;
2. at 20% the score reaches more target residents than Tree Equity Score 2026, interval above zero;
3. dropping the redlining clause from the Maryland rule lowers reach by less than 3 points, or lowers it no more than making
   the same number of residents eligible at random would.

Whatever fails is reported as failed. No second choice of rule after the locked areas are opened.

## Also reported

- Where missed target residents live: graded A, B, C, D, or land never graded.
- Other outcomes: total shade, hottest quarter by surface temperature, canopy gap. Residents of colour among those reached.
- Without block groups whose canopy comes from local lidar products; H at 10% of area; H from Tree Equity Score's own field.
- Baltimore on its own.

## Limits known in advance

The target includes low income and shade, so a rule that asks about income and trees is favoured by design. That is the
stated purpose of the law, and shade is measured by another instrument, but the size of the gain depends on this choice.
Shade data are from 2008-2022. Eligibility is not planting. HUD's list is narrower than the State's housing project definition.
