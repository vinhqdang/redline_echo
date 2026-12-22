"""Gaps at same-grade and different-grade HOLC borders on one raster set. Run from repo root. See PLAN_same_grade.md."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape
from shapely.strtree import STRtree
from shapely.validation import make_valid

import build_gaps as bg

bg.SUFFIX = "_wide"
F = pd.read_csv("land_improved/improved.csv")
F = F[~F.city.isin(["Queens", "Brooklyn", "Staten Island", "Bronx", "Manhattan"])]
F = F[~F.raw.astype(str).str.contains(r"res|;|,", case=False)].dropna(subset=["improved"])
G = {}
for f in json.load(open("data/holc_forms/mi.json"))["features"]:
    p = f["properties"]
    G[p["state"], p["city"], str(p["label"]).strip()] = make_valid(shape(f["geometry"]))
jobs = []
for k, g in F.groupby(["state", "city"]):
    g = g.sort_values(["grade", "label"]).reset_index(drop=True)
    geo = [G[(*k, x)] for x in g.label]
    tree, rows = STRtree(geo), []
    for i, a in enumerate(geo):
        for j in tree.query(a.buffer(.0005)):
            if j > i and a.distance(geo[j]) < .0005:
                rows.append((g.grade[i] + g.grade[j], g.label[i], g.label[j]))
    if rows:
        d = pd.DataFrame(rows, columns=["pair", "hi", "lo"])
        jobs.append((k, d, {x: G[(*k, x)] for x in set(d.hi) | set(d.lo)}))


def fetch(job):
    (st, name), _, geo = job
    P = [shapely.transform(q, lambda c: np.column_stack(bg.FWD.transform(c[:, 0], c[:, 1]))) for q in geo.values()]
    b = shapely.total_bounds(np.array(P))
    box = [int(b[0]) - 600, int(b[2]) + 600, int(b[1]) - 600, int(b[3]) + 600]
    for layer in bg.LAYERS:
        bg.raster(layer, f"{st}_{name}".replace(" ", "_").replace("/", "_") + bg.SUFFIX, box)


with ThreadPoolExecutor(6) as ex:
    list(ex.map(fetch, jobs))
if sys.argv[1:] != ["analyse-only"]:
    print(subprocess.run([sys.executable, "-W", "ignore", "baseline_test/add_temperature.py"], capture_output=True, text=True).stdout.count("_wide_lst.tif 4"), "new temperature grids from 4 scenes")
with ThreadPoolExecutor(6) as ex:
    d = pd.DataFrame([r for rows in ex.map(bg.city, jobs) for r in rows])
ix = F.set_index(["state", "city", "label"])
for s in ("hi", "lo"):
    key = list(zip(d.state, d.city, d[s]))
    d[f"age_{s}"] = [ix.age[k] for k in key]
    d[f"improved_{s}"] = [ix.improved[k] for k in key]
d.to_csv("baseline_test/border_gaps_all.csv", index=False, float_format="%.4f")
print(d[d.buf == 100].pair.value_counts().to_dict(), d.isna().sum().loc[lambda x: x > 0].to_dict())
