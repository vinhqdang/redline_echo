"""Analyses added after the first results were known. Writes checks.csv."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from analyse import rank

OUT = []


def put(name, e, lo=np.nan, hi=np.nan, n=np.nan):
    OUT.append((name, e, lo, hi, n))
    print(f"{name:92} {e:8.2f} [{lo:.2f}, {hi:.2f}] {n}")


d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str, "tract10": str})
d = d[d.canopy.notna() & d.heat.notna()].reset_index(drop=True)
t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid")
d["acres"] = pd.read_csv("md_program/space.csv", dtype={"geoid": str}).set_index("geoid").acres.reindex(d.geoid).fillna(0).to_numpy()
P, li = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy()
el, city = (d.on2021 == 1).to_numpy(), d.county.str.contains("Baltimore city", case=False).to_numpy()
q = d.qualifying.fillna("")
only = q.eq("Redlined").to_numpy()
u, un = pd.factorize(d.tract10)
g = np.random.default_rng(2)
C = np.array([np.bincount(g.integers(0, len(un), len(un)), minlength=len(un)) for _ in range(2000)])
agg = lambda x: np.bincount(u, np.asarray(x, float), len(un))
size = P[el].sum() / P.sum()


def cut(score):
    """The block groups with the lowest score that together hold as many residents as the map; the order in ties is random."""
    o = np.lexsort((np.random.default_rng(3).random(len(d)), score))
    m = np.zeros(len(d), bool)
    m[o[np.cumsum(P[o]) <= size * P.sum()]] = True
    return m


R = {c: rank(d, c).to_numpy() for c in ("canopy", "heat", "tes")}
R["low"] = rank(d.assign(m=-li), "m").to_numpy()
z = d.assign(all=1, m=-li)
S = {k: rank(z, c, by="all").to_numpy() for k, c in (("canopy", "canopy"), ("tes", "tes"), ("low", "m"))}
hot, low = R["heat"] >= .75, R["canopy"] <= .25
f = lambda m, x: 100 * (C @ agg(m * x)) / (C @ agg(x))
targets = {"low-income in hottest quarter": P * li * hot, "all low-income": P * li, "all in hottest quarter": P * hot}
unemp_only, red = q.eq("High Unemployment").to_numpy(), q.str.contains("Redlined").to_numpy()
ways = {
    "map 2021": el, "map 2024": (d.on2024 == 1).to_numpy(), "map 2026": (d.on2026 == 1).to_numpy(),
    "low canopy": cut(R["canopy"]), "Tree Equity Score": cut(R["tes"]), "low income": cut(R["low"]), "low income and low canopy, mean rank": cut(R["low"] + R["canopy"]),
    "low canopy, State ranks": cut(S["canopy"]), "Tree Equity Score, State ranks": cut(S["tes"]), "low income, State ranks": cut(S["low"]), "mean rank, State ranks": cut(S["low"] + S["canopy"]),
    "map without the unemployment test": el & ~unemp_only, "map without the redlining test": el & ~only,
    "map and canopy below the State middle": el & (S["canopy"] <= .5), "map and canopy below the county middle": el & (R["canopy"] <= .5), "map or least canopy quarter": el | low,
}
for k, m in ways.items():
    put(f"{k}: size", 100 * m @ P / P.sum())
    for n, T in targets.items():
        put(f"{k}: {n}", 100 * m @ T / T.sum(), *np.percentile(f(m, T), [2.5, 97.5]))
        if k != "map 2021":
            put(f"{k}: {n}, minus map 2021", 100 * (m @ T - el @ T) / T.sum(), *np.percentile(f(m, T) - f(el, T), [2.5, 97.5]))
    put(f"{k}: share of program trees on it", 100 * d.trees[m].sum() / d.trees.sum())
for a, b in (("low income and low canopy, mean rank", "Tree Equity Score"), ("low canopy", "Tree Equity Score"), ("low income and low canopy, mean rank", "low income"), ("low canopy", "low income")):
    for n, T in targets.items():
        put(f"{a} minus {b}: {n}", 100 * (ways[a] @ T - ways[b] @ T) / T.sum(), *np.percentile(f(ways[a], T) - f(ways[b], T), [2.5, 97.5]))
ua = d.assign(cu=d.county + d.ua)
T = P * li * (rank(ua, "heat", by="cu") >= .75).to_numpy()
m = cut(R["canopy"])
put("heat ranked within county and urban area: map 2021", 100 * el @ T / T.sum())
put("heat ranked within county and urban area: low canopy", 100 * m @ T / T.sum())

for k in ("High Unemployment", "Low Income", "Redlined"):
    m = q.eq(k).to_numpy()
    put(f"only {k}: share of eligible residents", 100 * P[m].sum() / P[el].sum())
    put(f"only {k}: low-income share", 100 * (P * li)[m].sum() / P[m].sum())
    put(f"only {k}: heat difference", (P * d.heat)[m].sum() / P[m].sum())
put("all: low-income share", 100 * (P * li).sum() / P.sum())
put("all: heat difference", (P * d.heat).sum() / P.sum())
put("Baltimore City: residents on the 2021 map", 100 * P[el & city].sum() / P[city].sum())


def ratio(name, w, flag, base, keep):
    """share of w in the flagged places over the share of base there, both within keep"""
    w, flag, base, keep = (np.asarray(x) for x in (w, flag, base, keep))
    s = [agg(np.where(keep, x, 0)) for x in (w * flag, w, base * flag, base)]
    e, b = [x.sum() for x in s], [C @ x for x in s]
    put(name, (e[0] / e[1]) / (e[2] / e[3]), *np.nanpercentile((b[0] / b[1]) / (b[2] / b[3]), [2.5, 97.5]), int(keep.sum()))


top = d.trees >= np.sort(d.trees)[-10]
put("trees in the ten block groups with most, percent", 100 * d.trees[top].sum() / d.trees.sum())
put("trees in polygon records, percent", 100 * d.ptrees.sum() / d.trees.sum())
for fl, l in ((low, "least canopy quarter"), (hot, "hottest quarter")):
    for v in ("trees", "sites"):
        ratio(f"{l}, {v}: all", d[v], fl, P, el)
        ratio(f"{l}, {v}: Baltimore urban area", d[v], fl, P, el & d.ua.str.startswith("Baltimore"))
        ratio(f"{l}, {v}: Washington urban area", d[v], fl, P, el & d.ua.str.startswith("Washington"))
    ratio(f"{l}, trees: without polygon records", d.trees - d.ptrees, fl, P, el)
    ratio(f"{l}, trees: without the ten block groups with most", d.trees, fl, P, el & ~top)
    for k in ("Baltimore city", "Prince George", "Montgomery"):
        ratio(f"{l}, trees: without {k}", d.trees, fl, P, el & ~d.county.str.contains(k, case=False))

# the State's list of large open sites covers land on its 2026 map, so only land on both maps can be compared
both = el & (d.on2026 == 1).to_numpy()
put("listed acres on the 2026 map, percent", 100 * d.acres[d.on2026 == 1].sum() / d.acres.sum())
put("both maps: share of trees where no site is listed", 100 * d.trees[both & (d.acres == 0)].sum() / d.trees[both].sum())
put("both maps: rank correlation of listed acres and trees, per resident", pd.Series(d.acres / P)[both].corr(pd.Series(d.trees / P)[both], method="spearman"))
for l, m in (("coolest half", R["heat"] < .5), ("hottest quarter", hot)):
    put(f"both maps, {l}: listed acres per 1,000 residents", 1000 * d.acres[both & m].sum() / P[both & m].sum())
X = pd.DataFrame({"heat": 4 * R["heat"], "pop": np.log(P), "acres": np.log1p(d.acres), "none": 1. * (d.acres == 0)})[both]
r = sm.GLM(d.trees[both], sm.add_constant(X), family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": u[both]})
for x in ("acres", "heat"):
    put(f"both maps: trees, log rate on {x}", r.params[x], r.params[x] - 1.96 * r.bse[x], r.params[x] + 1.96 * r.bse[x], int(both.sum()))

inc = t.income.reindex(d.tract10).to_numpy()
for l, m in (("only redlined", only), ("redlined and another test", red & ~only), ("not redlined, eligible in Baltimore City", el & city & ~red), ("all other eligible in Baltimore City", el & city & ~only), ("not redlined, eligible elsewhere", el & ~city & ~red), ("all", np.ones(len(d), bool))):
    k = m & ~np.isnan(inc)
    put(f"{l}: residents", P[m].sum(), n=d.tract10[m].nunique())
    put(f"{l}: mean of tract median incomes", np.average(inc[k], weights=P[k]))
    put(f"{l}: low-income share", 100 * (P * li)[m].sum() / P[m].sum())
    put(f"{l}: residents of color", 100 * np.nansum((P * d.poc)[m]) / P[m].sum())
    put(f"{l}: canopy", 100 * (P * d.canopy)[m].sum() / P[m].sum())
    put(f"{l}: heat difference", (P * d.heat)[m].sum() / P[m].sum())
    put(f"{l}: program trees", d.trees[m].sum())
    put(f"{l}: all recorded trees", (d.trees + d.vtrees + d.otrees)[m].sum())
    put(f"{l}: program trees per 1,000", 1000 * d.trees[m].sum() / P[m].sum())
put("only redlined: residents in Baltimore City, percent", 100 * P[only & city].sum() / P[only].sum())
put("only redlined: residents on the 2026 map, percent", 100 * P[only & (d.on2026 == 1)].sum() / P[only].sum())
put("rank correlation of canopy and heat", pd.Series(R["canopy"]).corr(pd.Series(R["heat"]), method="spearman"))
pd.DataFrame(OUT, columns="name estimate lo hi n".split()).to_csv("md_program/checks.csv", index=False, float_format="%.4f")
