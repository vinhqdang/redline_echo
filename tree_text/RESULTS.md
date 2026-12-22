# Tree descriptions in the 1930s and canopy in 2016: results

Follows `PLAN.md`. Order of commits: plan, hand coding, scripts, results. Run `forms.py`, `build.py`, `analyse.py`.

## Outcome

**Both conditions of the decision rule are met.** Within the same city and grade, and with the controls, areas whose
1930s form says trees or woods stand there have more canopy in 2016:

| | Points of canopy | 95% interval | Areas described with trees |
|---|---|---|---|
| All forms (main) | 4.1 | [2.8, 5.3] | 248 |
| Fresh set, never compared with canopy before | 4.9 | [2.8, 6.9] | 122 |
| 1937 set | 3.6 | [2.1, 5.0] | 126 |

3,688 areas in 111 cities. The areas described with trees are in about half of those cities. Mean canopy is 20.8%.

## Extra checks

| | Points | 95% interval |
|---|---|---|
| Fixed effects only, no controls | 6.1 | [4.0, 8.1] |
| Grades A-B | 4.3 | [3.0, 5.7] |
| Grades C-D | 3.5 | [0.5, 6.4] |
| At least 60% built up in the 1930s | 2.5 | [0.9, 4.1] |
| Form says few or no trees (27 areas) | 0.1 | [-4.3, 4.4] |
| Placebo: form mentions schools | 0.1 | [-0.9, 1.1] |

Leaving out any one city gives 3.8 to 4.4. Leaving out the five cities with most tree descriptions gives 4.5 [3.2, 5.7].

An independent review reproduced the estimates and intervals, and the canopy means. In its checks, made before the
number parsing was corrected:

- dropping the five most influential cities gives 3.4 [2.3, 4.5], fresh set 3.3 [1.9, 4.8];
- keeping only city-by-grade groups with at least five described areas gives 2.8 [0.7, 4.9] in 10 cities, and in the fresh
  set 2.9 [-1.4, 7.2] in 5 cities.

## Corrections after the first run

- Share of land improved now uses the first figure on the line (New York forms add a second, unrelated figure), and ages
  written as words are read. First-run values: main 4.14 [2.86, 5.41], fresh set 4.97 [2.87, 7.06].
- Left as they were: three forms with "treed", missed by the word list, and one arguable code (Terre Haute A2). The review
  found that changing them moves the main estimate by about 0.01.

## What it does not show

- It is persistence, not an effect of the grade.
- Part of it is woods on land not yet built up in the 1930s: the estimate falls to 2.5 in areas already mostly built up.
- Few forms mention trees (6%), mostly in grades A and B; only 7 grade D areas are described with trees. The forms
  cannot give the full 1930s canopy of an area or the share of today's gap between grades that existed then.
- "Few or no trees" does not go with less canopy today, so the forms are informative in one direction only.
- Forms were coded by one reader. For the 100 unmatched forms only the first 210 characters were read.
