# Can 1930s aerial photos give a pre-HOLC tree baseline?

Pilot, stopped at the reliability check. No comparison of tree cover by grade was made.

Each point was labelled twice (tree, building, open; lower case = unsure), shuffled and at a
different zoom the second time. Labels are provisional and machine-assisted, from one labeller;
no human reader has checked them. Agreement between two people is likely to be lower.

| Imagery | Points | Agreement | Kappa | Tree kappa (95% CI) | Unsure, pass 1 / 2 |
|---|---|---|---|---|---|
| Hartford + New Haven 1934 | 100 | 0.84 | 0.68 | 0.53 (0.23 to 0.77) | 64% / 57% |
| Milwaukee County 1937 | 100 | 0.87 | 0.73 | 0.70 (0.50 to 0.85) | 50% / 51% |

The stopping rule was poor agreement, or error that differs by grade. In Milwaukee, unsure labels
rise from 28% / 16% in grade A to 80% / 84% in grade D, and disagreement from 4% to 28%
(25 points per grade). Dense blocks hide the difference between tree, roof and shadow, so a
tree gap between grades would be mixed with a gap in how readable the photo is.

Not verified: the date of the Milwaukee HOLC map relative to the 1937 photos, and photo season.

Scripts: `sample_chips.py`, `sample_milwaukee.py` (sampling), `agreement.py` (table above).
