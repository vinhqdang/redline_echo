"""Shared by checks.py, housing.py: block groups, tract ranks and bootstrap of the comparison at equal size."""
import geopandas as gpd
import numpy as np
import pandas as pd

from analyse import load, rank

OUT = []


def put(name, e, lo=np.nan, hi=np.nan, n=np.nan):
    OUT.append((name, e, lo, hi, n))
    print(f"{name:104} {e:9.2f} [{lo:.2f}, {hi:.2f}] {n}")


d = load()
t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid")
raw = gpd.read_file("zip://data/tree_law/tes26/md.zip", ignore_geometry=True).set_index("GEOID")
d["health"] = raw.health_nor.replace(-9999, np.nan).reindex(d.geoid).to_numpy()
d["acres"] = pd.read_csv("md_program/space.csv", dtype={"geoid": str}).set_index("geoid").acres.reindex(d.geoid).fillna(0).to_numpy()
P, li, poc = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy(), d.poc.fillna(0).to_numpy()
E, city = d.e_any.to_numpy(), d.county.str.contains("Baltimore city", case=False).to_numpy()
u, un = pd.factorize(d.tract10)
C = np.array([np.bincount(g, minlength=len(un)) for g in np.random.default_rng(2).integers(0, len(un), (2000, len(un)))])
agg = lambda x: np.bincount(u, np.asarray(x, float), len(un))
f = lambda m, x: 100 * (C @ agg(m * x)) / (C @ agg(x))
pc = lambda z: np.nanpercentile(z, [2.5, 97.5])
size = P @ E / P.sum()

# tract values, in tracts as in the law
w = lambda c: (d[c] * P).groupby(u).sum() / pd.Series(P).where(d[c].notna()).groupby(u).sum()
T = pd.DataFrame({"county": d.groupby(u).county.first(), "pop": agg(P), "canopy": w("canopy"), "tes": w("tes"), "poor": -w("lowinc")})
T["income"] = t.income.reindex(un).to_numpy()
put("tracts without a median income", T.income.isna().sum(), n=len(T))
T["all"] = 1
T["ua"] = d.groupby(u).ua.agg(lambda x: x.mode()[0])


def ranks(D, cols, by):
    return {c: rank(D, c, by=by).reindex(D.index).to_numpy() for c in cols}


def cut(score, p, s=None):
    """The places with the lowest score that together hold at most the given share of residents; ties in random order."""
    o = np.lexsort((np.random.default_rng(3).random(len(p)), score))
    m = np.zeros(len(p))
    m[o[np.cumsum(p[o]) <= (s or size) * p.sum()]] = 1
    return m


def tract_ways(by, s=None, wt=1.):
    r = ranks(T, ("canopy", "tes", "income", "poor"), by)
    r["income"] = np.where(np.isnan(r["income"]), r["poor"], r["income"])
    q = T["pop"].to_numpy()
    return {"Tree Equity Score": cut(r["tes"], q, s)[u], "low canopy": cut(r["canopy"], q, s)[u], "low income": cut(r["income"], q, s)[u], "equal weight": cut(wt * r["income"] + r["canopy"], q, s)[u]}


d["poor"], d["all"] = -d.lowinc.fillna(0), 1
rb = ranks(d, ("canopy", "tes", "poor", "heat"), "county")
hot, low = rb["heat"] >= .75, rb["canopy"] <= .25
sick = (rank(d.assign(m=-d.health), "m", by="all").reindex(d.index) <= .25).to_numpy()
goals = {"low-income in hottest quarter": P * li * hot, "all low-income": P * li, "all in hottest quarter": P * hot, "residents of color in hottest quarter": P * poc * hot,
         "all residents of color": P * poc, "worst health quarter in hottest quarter": P * sick * hot}
two = dict(list(goals.items())[:3])
