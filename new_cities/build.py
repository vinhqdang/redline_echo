"""Border gaps in cities with older-layout forms. Uses rasters cached by tree_text/build.py. Run from the repo root.

`python build.py lst` first fetches summer surface temperature (slow). Writes new_cities/gaps.csv.
"""
import glob
import json
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.strtree import STRtree
from shapely.validation import make_valid

sys.path.insert(0, "baseline_test")
D = "data/tree_text"
FWD = Transformer.from_crs(4326, 5070, always_xy=True)
warnings.filterwarnings("ignore", "Mean of empty")


def cells(p, tr, shp):
    x0, y0, x1, y1 = p.bounds
    c = np.arange(max(0, int((x0 - tr.c) // 30)), min(shp[1], int((x1 - tr.c) // 30) + 1))
    w = np.arange(max(0, int((tr.f - y1) // 30)), min(shp[0], int((tr.f - y0) // 30) + 1))
    C, W = (m.ravel() for m in np.meshgrid(c, w))
    ok = shapely.contains_xy(p, tr.c + (C + .5) * tr.a, tr.f + (W + .5) * tr.e)
    return W[ok], C[ok]


if __name__ == "__main__":
    f = pd.read_csv(f"{D}/forms.csv", dtype={"label": str})
    used = set(map(tuple, pd.read_csv("baseline_test/border_gaps.csv", usecols=["state", "city"]).drop_duplicates().values))
    f = f[(f.layout == "older") & np.array([k not in used for k in zip(f.state, f.city)])].dropna(subset=["age", "income"])
    tags = {k: f"{k[0]}_{k[1]}".replace(" ", "_").replace("/", "_") for k in set(zip(f.state, f.city))}
    if sys.argv[1:] == ["lst"]:
        from add_temperature import one
        with ThreadPoolExecutor(8) as ex:
            for o, n in ex.map(one, [f"{D}/{t}_canopy.tif" for t in sorted(tags.values())]):
                print(os.path.basename(o), n, flush=True)
    G = {}
    for x in json.load(open("data/holc_forms/mi.json"))["features"]:
        p = x["properties"]
        if p["grade"] in tuple("ABCD"):
            g = make_valid(shape(x["geometry"]))
            g = shapely.transform(g, lambda c: np.column_stack(FWD.transform(c[:, 0], c[:, 1])))
            G[p["state"], p["city"], str(p["label"]).strip()] = (make_valid(g), p["grade"])
    rows = []
    for k, q in f.groupby(["state", "city"]):
        q = [(r, *G[k + (r.label,)]) for r in q.itertuples() if k + (r.label,) in G]
        with rasterio.open(f"{D}/{tags[k]}_canopy.tif") as d:
            can, tr = d.read(1).astype(float), d.transform
        can[can > 100] = np.nan
        R = {"canopy": can}
        if os.path.exists(f"{D}/{tags[k]}_lst.tif"):
            with rasterio.open(f"{D}/{tags[k]}_lst.tif") as d:
                R["lst"] = d.read(1).astype(float)
        t = STRtree([g for _, g, _ in q])
        for i, (a, ga, xa) in enumerate(q):
            for j in t.query(ga.buffer(60)):
                b, gb, xb = q[j]
                if not xa < xb:
                    continue
                line = ga.boundary.intersection(gb.buffer(60))
                if line.length < 100:
                    continue
                out = dict(state=k[0], city=k[1], pair=xa + xb, hi=a.label, lo=b.label)
                for s, r, g in (("hi", a, ga), ("lo", b, gb)):
                    w, c = cells(g.intersection(line.buffer(100)), tr, can.shape)
                    out.update({f"n_{s}": len(w), f"age_{s}": r.age, f"inc_{s}": r.income})
                    for y in ("canopy", "lst"):
                        out[f"{y}_{s}"] = np.nanmean(R[y][w, c]) if y in R and len(w) else np.nan
                rows.append(out)
    d = pd.DataFrame(rows)
    d = d[(d.n_hi > 0) & (d.n_lo > 0)]
    d.to_csv("new_cities/gaps.csv", index=False, float_format="%.5g")
    print(len(d), "borders", d.groupby(["state", "city"]).ngroups, "cities; with temperature", d.lst_hi.notna().sum())
