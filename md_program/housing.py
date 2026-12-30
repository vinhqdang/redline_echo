"""The fourth test of the law: housing projects. The State's map shows them as points, apart from the tracts. Writes housing.csv.

Points are the State's multifamily sites (836) and federal public housing buildings in the map's layers 0 and 1. The law does not say how much land around
a project counts, so three versions: land within 250 m, within 500 m, or only the residents of the projects themselves (2.2 per unit, all low-income, up to
the number of low-income residents not yet eligible in the block group). Rankings are cut again at the size each version gives.
"""
import json
import os

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

import ways as c
from build import parts

os.makedirs("data/md_program", exist_ok=True)
for i, f in ((0, "ProjType,ResUnits"), (1, "TOTAL_UNIT")):
    if not os.path.exists(p := f"data/md_program/housing{i}.geojson"):
        U = f"https://dnr.geodata.md.gov/dnrdata/rest/services/Forestry/5MT_TSNA/MapServer/{i}/query"
        F = []
        while True:
            j = requests.get(U, params={"where": "1=1", "outFields": f, "outSR": 4326, "f": "geojson", "orderByFields": "OBJECTID", "resultOffset": len(F), "resultRecordCount": 1000},
                             headers={"User-Agent": "python-client/1.0"}, timeout=60).json()["features"]
            F += j
            if len(j) < 1000:
                break
        json.dump({"type": "FeatureCollection", "features": F}, open(p, "w"))
s, h = (gpd.read_file(f"data/md_program/housing{i}.geojson").to_crs(26985) for i in (0, 1))
s, h = s[s.geometry.notna() & ~s.is_empty], h[h.geometry.notna() & ~h.is_empty]
pts = gpd.GeoSeries(pd.concat([s.geometry, h.geometry]), crs=26985)
print(len(s), "sites,", int(s.ResUnits.sum()), "units;", len(h), "buildings")
G = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["GEOID", "geometry"]].to_crs(26985).set_index("GEOID").loc[c.d.geoid].reset_index()
M = gpd.read_file("data/md_program/map2021.geojson").to_crs(26985)[["geometry"]]
at = gpd.sjoin(gpd.GeoDataFrame({"units": pd.concat([s.ResUnits.fillna(0), h.TOTAL_UNIT.fillna(0).clip(lower=0)]).to_numpy()}, geometry=pts.values, crs=26985), G, predicate="within")
off = at[gpd.sjoin(at[["geometry"]], M, how="left", predicate="within").groupby(level=0).index_right.first().isna().to_numpy()] if len(at) else at
units = off.groupby("GEOID").units.sum().reindex(c.d.geoid).fillna(0).to_numpy()
OUT = []


def put(*r):
    OUT.append(r)
    print(f"{r[0]:95} {r[1]:7.2f} [{r[2]:.2f}, {r[3]:.2f}]")


put("sites and buildings off the 2021 map", len(off), np.nan, np.nan)
put("units off the 2021 map, thousand", units.sum() / 1e3, np.nan, np.nan)
V = {}
for r in (250, 500):
    m = gpd.GeoDataFrame(geometry=pd.concat([M.geometry, gpd.GeoSeries([pts.buffer(r).union_all()], crs=26985)], ignore_index=True), crs=26985)
    e = np.maximum(parts(G, m, np.zeros(len(m), bool))["any"].to_numpy(), c.E)
    V[f"within {r} m"] = (e, e)
add = np.minimum(2.2 * units, (1 - c.E) * c.P * c.li)
V["residents of projects"] = (c.E + add / c.P, np.where(c.P * c.li > 0, c.E + add / np.maximum(c.P * c.li, 1e-9), c.E))
for v, (e, el) in V.items():
    size = c.P @ e / c.P.sum()
    put(f"{v} | size", 100 * size, np.nan, np.nan)
    w = c.tract_ways("county", size)
    for n, x in c.two.items():
        z = el if "low-income" in n else e
        put(f"{v} | map with housing | {n}", 100 * z @ x / x.sum(), *c.pc(c.f(z, x)))
        for k in ("equal weight", "Tree Equity Score"):
            put(f"{v} | {k} minus map with housing | {n}", 100 * (w[k] - z) @ x / x.sum(), *c.pc(c.f(w[k], x) - c.f(z, x)))
    # other definitions of hot places, tracts ranked in the same unit or within counties
    for tl, tu in (("urban area", "ua"), ("State", "all")):
        x = c.P * c.li * (c.rank(c.d, "heat", by=tu).reindex(c.d.index) >= .75).to_numpy()
        put(f"{v} | hot within {tl} | map with housing", 100 * el @ x / x.sum(), *c.pc(c.f(el, x)))
        for rl, ru in (("county", "county"), (tl, tu)):
            m = c.tract_ways(ru, size)["equal weight"]
            put(f"{v} | hot within {tl} | equal weight, ranks within {rl}, minus map with housing", 100 * (m - el) @ x / x.sum(), *c.pc(c.f(m, x) - c.f(el, x)))

# rankings that leave every county the share of residents it has on the map, without and with land near housing
r = c.ranks(c.T, ("canopy", "tes", "income", "poor"), "county")
r["income"] = np.where(np.isnan(r["income"]), r["poor"], r["income"])
q, tie = c.T["pop"].to_numpy(), np.random.default_rng(3).random(len(c.T))
X = {**c.goals, **{f"low-income, hot within {tl}": c.P * c.li * (c.rank(c.d, "heat", by=tu).reindex(c.d.index) >= .75).to_numpy() for tl, tu in (("urban area", "ua"), ("State", "all"))},
     "low-income residents of Baltimore City": c.P * c.li * c.city}


def by_county(z, e, whole=False):
    """Tracts in order of z within each county, up to the residents of the county on map e; the last tract counts in part."""
    out = np.zeros(len(q))
    for g in c.T.county.unique():
        i = np.flatnonzero(c.T.county == g)
        i = i[np.lexsort((tie[i], z[i]))]
        out[i] = np.clip(((c.P * e)[(c.d.county == g).to_numpy()].sum() - (np.cumsum(q[i]) - q[i])) / np.maximum(q[i], 1), 0, 1)
    return (np.floor(out + 1e-9) if whole else out)[c.u]


for v, e in {"no housing": c.E, **{k: V[k][0] for k in ("within 250 m", "within 500 m")}}.items():
    m, s = by_county(r["income"] + r["canopy"], e), by_county(r["tes"], e)
    put(f"same share per county, {v} | size", 100 * m @ c.P / c.P.sum(), np.nan, np.nan)
    for n, x in X.items():
        put(f"same share per county, {v} | equal weight | {n}", 100 * m @ x / x.sum(), *c.pc(c.f(m, x)))
        for l, z in (("map", e), ("Tree Equity Score", s)):
            put(f"same share per county, {v} | equal weight minus {l} | {n}", 100 * (m - z) @ x / x.sum(), *c.pc(c.f(m, x) - c.f(z, x)))
m = by_county(r["income"] + r["canopy"], c.E)
for l, z in (("lose", c.E * (1 - m)), ("gain", (1 - c.E) * m)):
    put(f"same share per county, no housing | {l} | residents, thousand", c.P @ z / 1e3, np.nan, np.nan)
    put(f"same share per county, no housing | {l} | percent of residents", 100 * c.P @ z / c.P.sum(), np.nan, np.nan)
    put(f"same share per county, no housing | {l} | percent of eligible residents", 100 * c.P @ z / (c.P @ c.E), np.nan, np.nan)
    for k, x in (("low-income share", 100 * c.li), ("residents of color", 100 * c.poc), ("canopy", c.d.canopy), ("heat difference", c.d.heat)):
        put(f"same share per county, no housing | {l} | {k}", (c.P * z) @ x / (c.P @ z), np.nan, np.nan)
m = by_county(r["income"] + r["canopy"], c.E, whole=True)
put("same share per county, whole tracts only | size", 100 * m @ c.P / c.P.sum(), np.nan, np.nan)
for n, x in X.items():
    put(f"same share per county, whole tracts only | equal weight minus map | {n}", 100 * (m - c.E) @ x / x.sum(), *c.pc(c.f(m, x) - c.f(c.E, x)))
pd.DataFrame(OUT, columns="name estimate lo hi".split()).to_csv("md_program/housing.csv", index=False, float_format="%.4f")
