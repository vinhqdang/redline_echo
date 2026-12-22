"""Join hand-coded forms to HOLC areas, 2016 canopy (NLCD) and terrain (3DEP). Run after forms.py from the repo root.

Rasters are cached in data/tree_text/. Rerun if the time limit stops it. Writes tree_text/areas.csv.
"""
import json
import os
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.validation import make_valid

D = "data/tree_text"
WCS = ("https://www.mrlc.gov/geoserver/mrlc_download/wcs?service=WCS&version=2.0.1&request=GetCoverage"
       "&coverageId=mrlc_download__nlcd_tcc_conus_2016_v2021-4&subset=X({},{})&subset=Y({},{})&format=image/geotiff")
DEM = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?"
FWD = Transformer.from_crs(4326, 5070, always_xy=True)


def fetch(url, path):
    for t in range(6):
        if os.path.exists(path):
            return
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "python-client/1.0"})
            b = urllib.request.urlopen(r, timeout=60).read()
            if b[:2] in (b"II", b"MM"):
                open(path, "wb").write(b)
        except Exception:
            time.sleep(2 ** t)
    if not os.path.exists(path):
        raise RuntimeError(path)


def cells(poly, tr, shp):
    x0, y0, x1, y1 = poly.bounds
    c = np.arange(max(0, int((x0 - tr.c) // tr.a)), min(shp[1], int((x1 - tr.c) // tr.a) + 1))
    w = np.arange(max(0, int((tr.f - y1) // -tr.e)), min(shp[0], int((tr.f - y0) // -tr.e) + 1))
    C, W = (m.ravel() for m in np.meshgrid(c, w))
    ok = shapely.contains_xy(poly, tr.c + (C + .5) * tr.a, tr.f + (W + .5) * tr.e)
    return W[ok], C[ok]


def city(job):
    (st, name), geo = job
    P = {k: shapely.transform(g, lambda c: np.column_stack(FWD.transform(c[:, 0], c[:, 1]))) for k, g in geo.items()}
    b = shapely.total_bounds(np.array(list(P.values())))
    x0, y0, x1, y1 = (int(v) for v in (b[0] - 300, b[1] - 300, b[2] + 300, b[3] + 300))
    tag = f"{st}_{name}".replace(" ", "_").replace("/", "_")
    fetch(WCS.format(x0, x1, y0, y1), f"{D}/{tag}_canopy.tif")
    nx, ny = round((x1 - x0) / 30), round((y1 - y0) / 30)
    fetch(DEM + urllib.parse.urlencode(dict(bbox=f"{x0},{y0},{x1},{y1}", bboxSR=5070, imageSR=5070, size=f"{nx},{ny}",
                                            format="tiff", pixelType="F32", interpolation="RSP_BilinearInterpolation", noData=-9999,
                                            f="image")), f"{D}/{tag}_dem.tif")
    with rasterio.open(f"{D}/{tag}_canopy.tif") as r:
        can, ct = r.read(1).astype(float), r.transform
    can[can > 100] = np.nan
    with rasterio.open(f"{D}/{tag}_dem.tif") as r:
        z, zt = r.read(1).astype(float), r.transform
    z[(z < -500) | (z > 9000)] = np.nan
    gy, gx = np.gradient(z, abs(zt.e), zt.a)
    slope = 100 * np.hypot(gx, gy)
    mid = shapely.centroid(shapely.union_all(list(P.values())))
    out = []
    for k, p in P.items():
        if p.area < 50000:
            continue
        i, j = cells(p, ct, can.shape)
        q, s = cells(p, zt, z.shape)
        h = z[q, s]
        out.append(dict(state=st, city=name, label=k, ha=p.area / 1e4, canopy=np.nanmean(can[i, j]), n_px=len(i),
                        slope=np.nanmean(slope[q, s]), relief=np.nanpercentile(h, 95) - np.nanpercentile(h, 5),
                        centre_km=p.centroid.distance(mid) / 1000))
    return out


if __name__ == "__main__":
    f = pd.read_csv(f"{D}/forms.csv", dtype={"label": str}).drop(columns=["text", "name"])
    c = pd.read_csv("tree_text/hand_codes.csv", dtype={"label": str})
    f = f.merge(c, on=["state", "city", "label", "layout"], how="left", validate="1:1")
    f["code"] = f.code.fillna(0).astype(int)
    G, grade = {}, {}
    for x in json.load(open("data/holc_forms/mi.json"))["features"]:
        p = x["properties"]
        k = (p["state"], p["city"], str(p["label"]).strip())
        if p["grade"] in tuple("ABCD"):
            g = make_valid(shape(x["geometry"]))
            G[k] = shapely.union(G[k], g) if k in G else g
            grade[k] = p["grade"]
    keys = [k for k in zip(f.state, f.city, f.label) if k in G]
    jobs = {}
    for k in keys:
        jobs.setdefault(k[:2], {})[k[2]] = G[k]
    print("forms", len(f), "with a graded boundary", len(keys), "cities", len(jobs), flush=True)
    with ThreadPoolExecutor(5) as ex:
        a = pd.DataFrame([r for rows in ex.map(city, jobs.items()) for r in rows])
    a["grade"] = [grade[k] for k in zip(a.state, a.city, a.label)]
    d = a.merge(f, on=["state", "city", "label"], validate="1:1")
    d.to_csv("tree_text/areas.csv", index=False, float_format="%.5g")
    print("areas >= 5 ha", len(d), "missing", d[["canopy", "slope", "relief", "age", "income", "improved"]].isna().sum().to_dict())
