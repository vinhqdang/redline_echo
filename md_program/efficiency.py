"""Efficiency of targeting and intervals that allow for spatial dependence. Needs only the tables in this folder and the Census gazetteer of 2010 tracts.

Added on 30 December 2026, after all other results. Completeness is the share of a group that is eligible (called reach elsewhere); efficiency is the
share of eligible residents who belong to the group. The second part repeats the main comparisons with bootstrap draws of square blocks of land in
place of single tracts, because neighboring tracts are alike.
Usage: python md_program/efficiency.py path/to/Gaz_tracts_national.zip"""
import sys

import geopandas as gpd
import numpy as np
import pandas as pd

from analyse import load, rank

OUT = []
d = load()
t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid")
P, li, E = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy(), d.e_any.to_numpy()
u, un = pd.factorize(d.tract10)
agg = lambda x: np.bincount(u, np.asarray(x, float), len(un))
size = P @ E / P.sum()
w = lambda c: (d[c] * P).groupby(u).sum() / pd.Series(P).where(d[c].notna()).groupby(u).sum()
T = pd.DataFrame({"county": d.groupby(u).county.first(), "pop": agg(P), "canopy": w("canopy"), "tes": w("tes"), "poor": -w("lowinc")})
T["income"] = t.income.reindex(un).to_numpy()
d["all"] = 1
r = {c: rank(T, c).reindex(T.index).to_numpy() for c in ("canopy", "tes", "income", "poor")}
r["income"] = np.where(np.isnan(r["income"]), r["poor"], r["income"])
r["equal weight"] = r["income"] + r["canopy"]
q, tie = T["pop"].to_numpy(), np.random.default_rng(3).random(len(T))


def cut(z):
    """Whole tracts in order of z until they hold as many residents as the map."""
    o, m = np.lexsort((tie, z)), np.zeros(len(q))
    m[o[np.cumsum(q[o]) <= size * q.sum()]] = 1
    return m[u]


def by_county(z):
    """The same within each county, up to its eligible residents on the map; the last tract counts in part."""
    out = np.zeros(len(q))
    for g in T.county.unique():
        i = np.flatnonzero(T.county == g)
        i = i[np.lexsort((tie[i], z[i]))]
        out[i] = np.clip(((P * E)[(d.county == g).to_numpy()].sum() - (np.cumsum(q[i]) - q[i])) / np.maximum(q[i], 1), 0, 1)
    return out[u]


W = {"map 2021": E}
for k, n in (("tes", "Tree Equity Score"), ("canopy", "low canopy"), ("income", "low income"), ("equal weight", "equal weight")):
    W[n], W[n + ", county shares kept"] = cut(r[k]), by_county(r[k])
hot = {n: (rank(d, "heat", by=b).reindex(d.index) >= .75).to_numpy() for n, b in (("county", "county"), ("urban area", "ua"), ("State", "all"))}
G = {"all low-income": P * li, **{f"low-income, hot in {n}": P * li * h for n, h in hot.items()}, "all, hot in county": P * hot["county"]}

z = pd.read_csv(sys.argv[1], sep="\t", dtype={"GEOID": str}, encoding="latin-1")
z.columns = z.columns.str.strip()
z = z.set_index("GEOID").reindex(un)
assert z.INTPTLAT.notna().all()
xy = gpd.GeoSeries(gpd.points_from_xy(z.INTPTLONG, z.INTPTLAT), crs=4269).to_crs(26985)


def draws(km):
    """Weights of tracts in 2,000 draws of blocks; km = 0 draws single tracts."""
    b = np.arange(len(un)) if km == 0 else pd.factorize(pd.Series(list(zip(xy.x // (1000 * km), xy.y // (1000 * km)))))[0]
    n = b.max() + 1
    return np.array([np.bincount(g, minlength=n)[b] for g in np.random.default_rng(2).integers(0, n, (2000, n))]), n


def put(units, n, measure, group, way, e, x):
    lo, hi = np.percentile(x, [2.5, 97.5])
    OUT.append((units, n, measure, group, way, e, lo, hi))
    print(f"{units:9} {n:5} {measure:12} {group:27} {way:62} {e:6.2f} [{lo:.2f}, {hi:.2f}]")


for km in (0, 5, 10, 20):
    C, n = draws(km)
    s = "tracts" if km == 0 else f"{km} km"
    B = {k: C @ agg(m * P) for k, m in W.items()}
    for g, x in G.items():
        for name, den, bden in (("completeness", {k: x.sum() for k in W}, dict.fromkeys(W, C @ agg(x))), ("efficiency", {k: m @ P for k, m in W.items()}, B)):
            v = {k: 100 * m @ x / den[k] for k, m in W.items()}
            b = {k: 100 * (C @ agg(m * x)) / bden[k] for k, m in W.items()}
            if km == 0:
                for k in W:
                    put(s, n, name, g, k, v[k], b[k])
            for a in ("equal weight", "equal weight, county shares kept"):
                for c in ("map 2021", a.replace("equal weight", "Tree Equity Score")):
                    put(s, n, name, g, f"{a} minus {c}", v[a] - v[c], b[a] - b[c])
print("low-income share of urban residents", round(100 * P @ li / P.sum(), 2), "size", round(100 * size, 2))
pd.DataFrame(OUT, columns="units n measure group way estimate lo hi".split()).to_csv("md_program/efficiency.csv", index=False, float_format="%.4f")
