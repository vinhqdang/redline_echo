# Boundary pilot (10 cities)

Why do boundary estimates of the temperature gap grow with bandwidth? Ten
cities, chosen by sample size, 866k points. Full output in `results.txt`.

Run order: `python download_data.py` (HOLC), then `extract_points.py`
(Landsat, ~3 min), `match_roads.py` (FHWA HPMS 2022, ~3 min), then
`test_blur_donut.py`, `test_local_fe.py`, `test_roads_rings.py`.
`blur_model.py` is a standalone simulation. Data go to `data/pilot/`
(untracked).

- **Thermal pixel size** matters little: degrading NDVI to 90 m keeps ~90% of
  the 400 m bandwidth estimate.
- **Dropping points within 100 m** raises the temperature gap from +0.15 to
  +0.38 C (400 m bandwidth, 1 km cell fixed effects). Fake boundaries 500 m
  away show no significant jump.
- **Arterial roads do not explain it.** The strip along arterial boundaries is
  hotter (+0.67 C) but on both sides alike; the gain is the same with an
  arterial (+0.26) and without a big road (+0.21), difference +0.04
  [-0.12, +0.19].
- **Mean gap by distance** (border fixed effects): +0.24 C at 0-100 m, +0.55 C
  at 100-200 m, +0.65 C at 200-300 m.

These are differences between the two sides today, not causal effects of the
HOLC maps. The data cannot separate an imprecisely drawn line from a truly
gradual transition.
