"""Balance of adjacent, largely undeveloped areas of different HOLC grade. Run from repo root. See PLAN.md."""
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy import stats
from shapely.geometry import shape
from shapely.validation import make_valid

RAIL = "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_North_American_Rail_Network_Lines/FeatureServer/0/query"
DEM = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/getSamples"
DOWNTOWN = json.load(open("land_improved/downtown.json"))  # "ST|City": [lon, lat]


def post(url, **q):
    q["f"] = "json"
    for t in range(4):
        try:
            r = urllib.request.Request(url, urllib.parse.urlencode(q).encode(), {"User-Agent": "python-client/1.0"})
            d = json.loads(urllib.request.urlopen(r, timeout=60).read())
            if "error" not in d:
                return d
        except Exception:
            pass
        time.sleep(2 ** t)
    raise RuntimeError(url)


def sample(poly, n, rng):
    b, out = poly.bounds, []
    while len(out) < n:
        p = rng.uniform(b[:2], b[2:], (400, 2))
        out += list(p[shapely.contains_xy(poly, p[:, 0], p[:, 1])])
    return np.array(out[:n])


def city(args):
    (st, name), pairs, geo, seed = args
    rng = np.random.default_rng(seed)
    lon, lat = DOWNTOWN[f"{st}|{name}"]
    epsg = 32600 + int((lon + 180) // 6) + 1
    fwd, inv = (Transformer.from_crs(a, b, always_xy=True) for a, b in ((4326, epsg), (epsg, 4326)))
    P = {k: shapely.transform(g, lambda c: np.column_stack(fwd.transform(c[:, 0], c[:, 1]))) for k, g in geo.items()}
    rows = []
    for r in pairs.itertuples():
        hi, lo = P[r.hi], P[r.lo]
        line = hi.boundary.intersection(lo.buffer(60))
        for side, poly in (("hi", hi), ("lo", lo)):
            zone = poly.intersection(line.buffer(300))
            if line.length < 100 or zone.area < 5000:
                break
            for x, y in sample(zone, 40, rng):
                rows.append((st, name, r.pair, r.hi, r.lo, side, x, y))
    d = pd.DataFrame(rows, columns="state city pair hi lo side x y".split())
    if d.empty:
        return d
    # elevation at the point and 30 m either way, for slope
    pts = np.vstack([d[["x", "y"]].values + o for o in ((0, 0), (30, 0), (-30, 0), (0, 30), (0, -30))])
    ll = np.column_stack(inv.transform(pts[:, 0], pts[:, 1]))
    z = np.full(len(ll), np.nan)
    for i in range(0, len(ll), 800):
        g = json.dumps({"points": ll[i:i + 800].round(6).tolist(), "spatialReference": {"wkid": 4326}})
        for s in post(DEM, geometry=g, geometryType="esriGeometryMultipoint", returnFirstValueOnly="true",
                      interpolation="RSP_BilinearInterpolation")["samples"]:
            try:
                z[i + s["locationId"]] = float(s["value"])
            except ValueError:
                pass
    z = z.reshape(5, -1)
    d["elevation_m"] = z[0]
    d["slope_pct"] = np.hypot((z[1] - z[2]) / 60, (z[3] - z[4]) / 60) * 100
    x0, y0, x1, y1 = d.x.min() - 8000, d.y.min() - 8000, d.x.max() + 8000, d.y.max() + 8000
    c = np.column_stack(inv.transform([x0, x1], [y0, y1])).ravel()
    lines, off = [], 0
    while True:
        q = post(RAIL, where="1=1", geometry=",".join(map(str, c)), geometryType="esriGeometryEnvelope", inSR=4326,
                 outSR=epsg, outFields="OBJECTID", orderByFields="OBJECTID", resultOffset=off, resultRecordCount=2000)
        lines += [p for f in q["features"] for p in f["geometry"]["paths"]]
        off += len(q["features"])
        if not q.get("exceededTransferLimit"):
            break
    rail = shapely.multilinestrings([shapely.linestrings(np.array(p)[:, :2]) for p in lines if len(p) > 1])
    d["rail_m"] = shapely.distance(shapely.points(d.x, d.y), rail)
    d["rail_200m"] = (d.rail_m < 200).astype(float)
    cx, cy = fwd.transform(lon, lat)
    d["downtown_m"] = np.hypot(d.x - cx, d.y - cy)
    return d


def report(s, items, title):
    print(f"\n{title}: {s.groupby(['state', 'city', 'hi', 'lo']).ngroups} pairs, {s.groupby(['state', 'city']).ngroups} cities")
    w = s.pivot(index=["state", "city", "hi", "lo"], columns="side", values=items)
    for v in items:
        g = (w[v]["lo"] - w[v]["hi"]).dropna()
        sd = np.nanstd(w[v].values)
        print(f"  {v:12s} n={len(g):3d} hi={w[v]['hi'].mean():8.2f} diff={g.mean():+8.2f} std={g.mean() / sd:+.2f} p={stats.ttest_1samp(g, 0).pvalue:.3f}")


if __name__ == "__main__":
    P = pd.read_csv("land_improved/pairs.csv", dtype={"hi": str, "lo": str})
    P = P[(P.imp_hi <= 60) & (P.imp_lo <= 60)]
    G = {}
    for f in json.load(open("data/holc_forms/mi.json"))["features"]:
        p = f["properties"]
        G.setdefault((p["state"], p["city"]), {})[str(p["label"]).strip()] = make_valid(shape(f["geometry"]))
    jobs = [(k, g, {a: G[k][a] for a in set(g.hi) | set(g.lo)}, i) for i, (k, g) in enumerate(P.groupby(["state", "city"]))]
    with ThreadPoolExecutor(6) as ex:
        d = pd.concat(ex.map(city, jobs))
    env = ["elevation_m", "slope_pct", "rail_m", "rail_200m", "downtown_m"]
    s = d.groupby(["state", "city", "pair", "hi", "lo", "side"])[env].mean().reset_index()
    F = pd.read_csv("land_improved/improved.csv").set_index(["state", "city", "label"])
    black = {}
    for k, y, f, forms in json.load(open("data/holc_forms/ads_all.json")):
        for lab, v in (forms.items() if isinstance(forms, dict) else ()):
            t = ((v.get("areaDesc") or {}).get("2") or {}) if isinstance(v, dict) else {}
            t = t.get("d") if isinstance(t, dict) else None
            if isinstance(t, dict):
                m = re.search(r"\d+(\.\d+)?", str(t.get("2")))
                black[k[0], k[1], lab] = float(m[0]) if m else (0.0 if re.match(r"\s*(no|0)", str(t.get("1")), re.I) else np.nan)
    key = [(a.state, a.city, a.hi if a.side == "hi" else a.lo) for a in s.itertuples()]
    s["improved"] = [F.improved[k] for k in key]
    s["age"] = [F.age[k] for k in key]
    s["black_pct"] = [black.get(k, np.nan) for k in key]
    s.to_csv("land_improved/balance_sides.csv", index=False, float_format="%.3f")
    items = env + ["improved", "age", "black_pct"]
    for cut in (50, 60):
        m = s.groupby(["state", "city", "hi", "lo"]).improved.transform("max") <= cut
        for p in ("BC", "CD"):
            report(s[m & (s.pair == p)], items, f"{p}, both <= {cut}%")
