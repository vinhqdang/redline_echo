"""Border-level canopy, impervious (NLCD 2016) and temperature gaps at HOLC borders. Run from repo root. See PLAN.md."""
import json
import os
import time
import urllib.request
import warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.validation import make_valid

LAYERS = {"canopy": "nlcd_tcc_conus_2016_v2021-4", "imperv": "NLCD_2016_Impervious_L48"}
WCS = ("https://www.mrlc.gov/geoserver/mrlc_download/wcs?service=WCS&version=2.0.1&request=GetCoverage"
       "&coverageId=mrlc_download__{}&subset=X({},{})&subset=Y({},{})&format=image/geotiff")
SUFFIX = ""  # separate raster cache for a wider set of areas
FWD = Transformer.from_crs(4326, 5070, always_xy=True)


def raster(layer, tag, box):
    path = f"data/nlcd/{tag}_{layer}.tif"
    for t in range(4):
        if not os.path.exists(path):
            r = urllib.request.Request(WCS.format(LAYERS[layer], *box), headers={"User-Agent": "python-client/1.0"})
            try:
                b = urllib.request.urlopen(r, timeout=90).read()
                if b[:2] in (b"II", b"MM"):
                    open(path, "wb").write(b)
            except Exception:
                time.sleep(2 ** t)
        if os.path.exists(path):
            with rasterio.open(path) as d:
                a = d.read(1).astype(float)
                return np.where(a > 100, np.nan, a), d.transform
    raise RuntimeError(path)


def city(job):
    (st, name), pairs, geo = job
    P = {k: shapely.transform(g, lambda c: np.column_stack(FWD.transform(c[:, 0], c[:, 1]))) for k, g in geo.items()}
    b = shapely.total_bounds(np.array(list(P.values())))
    box = [int(b[0]) - 600, int(b[2]) + 600, int(b[1]) - 600, int(b[3]) + 600]
    tag = f"{st}_{name}".replace(" ", "_").replace("/", "_") + SUFFIX
    R = {k: raster(k, tag, box) for k in LAYERS}
    a, tr = R["canopy"]
    with rasterio.open(f"data/nlcd/{tag}_lst.tif") as t:  # from add_temperature.py
        R["lst"] = (t.read(1).astype(float), t.transform)
    assert R["lst"][0].shape == a.shape and R["imperv"][0].shape == a.shape and R["imperv"][1] == tr
    rows = []
    for r in pairs.itertuples():
        hi, lo = P[r.hi], P[r.lo]
        line = hi.boundary.intersection(lo.buffer(60))
        if line.length < 100:
            continue
        for buf in (100, 300):
            out = dict(state=st, city=name, pair=r.pair, hi=r.hi, lo=r.lo, buf=buf)
            for side, poly in (("hi", hi), ("lo", lo)):
                z = poly.intersection(line.buffer(buf))
                x0, y0, x1, y1 = z.bounds
                c = np.arange(int((x0 - tr.c) // 30), int((x1 - tr.c) // 30) + 1)
                w = np.arange(int((tr.f - y1) // 30), int((tr.f - y0) // 30) + 1)
                C, W = (m.ravel() for m in np.meshgrid(c, w))
                ok = shapely.contains_xy(z, tr.c + (C + .5) * 30, tr.f - (W + .5) * 30)
                out[f"n_{side}"] = int(ok.sum())
                for k in R:
                    out[f"{k}_{side}"] = np.nanmean(R[k][0][W[ok], C[ok]]) if ok.any() else np.nan
            rows.append(out)
    return rows


if __name__ == "__main__":
    warnings.filterwarnings("ignore", "Mean of empty")
    F = pd.read_csv("land_improved/improved.csv").set_index(["state", "city", "label"])
    P = pd.read_csv("land_improved/pairs.csv", dtype={"hi": str, "lo": str})
    G = {}
    for f in json.load(open("data/holc_forms/mi.json"))["features"]:
        p = f["properties"]
        G.setdefault((p["state"], p["city"]), {})[str(p["label"]).strip()] = make_valid(shape(f["geometry"]))
    jobs = [(k, g, {x: G[k][x] for x in set(g.hi) | set(g.lo)}) for k, g in P.groupby(["state", "city"])]
    with ThreadPoolExecutor(6) as ex:
        d = pd.DataFrame([r for rows in ex.map(city, jobs) for r in rows])
    for s in ("hi", "lo"):
        key = list(zip(d.state, d.city, d[s]))
        d[f"age_{s}"] = [F.age[k] for k in key]
        d[f"improved_{s}"] = [F.improved[k] for k in key]
    d.to_csv("baseline_test/border_gaps.csv", index=False, float_format="%.4f")
    print(len(P), "listed pairs;", len(d) // 2, "borders with a shared line >= 100 m in", d.groupby(["state", "city"]).ngroups, "cities")
