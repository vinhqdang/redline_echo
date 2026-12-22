"""Checks thought of after the results were known: room to plant, large projects, single counties, other tools. Writes checks.csv."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from analyse import rank

OUT = []


def put(name, e, lo=np.nan, hi=np.nan, n=np.nan):
    OUT.append((name, e, lo, hi, n))
    print(f"{name:88} {e:8.2f} [{lo:.2f}, {hi:.2f}] {n}")


d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str, "tract10": str})
d = d[d.canopy.notna() & d.heat.notna()].reset_index(drop=True)
s = pd.read_csv("md_program/space.csv", dtype={"geoid": str}).set_index("geoid")
d["acres"] = s.acres.reindex(d.geoid).fillna(0).to_numpy()
d["r_canopy"], d["r_heat"], d["r_tes"], d["r_low"] = rank(d, "canopy"), rank(d, "heat"), rank(d, "tes"), rank(d.assign(m=-d.lowinc.fillna(0)), "m")
el = (d.on2021 == 1).to_numpy()
u, un = pd.factorize(d.tract10)
r = np.random.default_rng(2)
C = np.array([np.bincount(r.integers(0, len(un), len(un)), minlength=len(un)) for _ in range(2000)])
agg = lambda x: np.bincount(u, np.asarray(x, float), len(un))


def ratio(name, w, flag, base, keep):
    z = [agg(np.where(keep, x, 0)) for x in (w * flag, w, base * flag, base)]
    q = [C @ x for x in z]
    e = [x.sum() for x in z]
    put(name, (e[0] / e[1]) / (e[2] / e[3]), *np.nanpercentile((q[0] / q[1]) / (q[2] / q[3]), [2.5, 97.5]), int(keep.sum()))


P = d["pop"].to_numpy(float)
hot, low = (d.r_heat >= .75).to_numpy(), (d.r_canopy <= .25).to_numpy()
put("listed acres on eligible land", d.acres[el].sum())
put("share of listed acres in hottest quarter, eligible land", 100 * d.acres[el & hot].sum() / d.acres[el].sum())
put("share of listed acres in least canopy quarter, eligible land", 100 * d.acres[el & low].sum() / d.acres[el].sum())
big = np.where(d.trees > np.sort(d.trees)[-10], 0, d.trees)
for f, l in ((hot, "hottest quarter"), (low, "least canopy quarter")):
    for v in ("trees", "sites"):
        w = d[v].to_numpy(float)
        ratio(f"ratio to residents, {l}, {v}", w, f, P, el)
        ratio(f"ratio to listed acres, {l}, {v}", w, f, d.acres.to_numpy(), el)
        for k in ("Baltimore city", "Prince George's", "Montgomery"):
            ratio(f"ratio to residents, {l}, {v}, without {k}", w, f, P, el & ~d.county.str.contains(k, case=False).to_numpy())
    ratio(f"ratio to residents, {l}, trees, without the ten block groups with most trees", big, f, P, el & (big == d.trees).to_numpy())
    m = el & (d.acres > 0).to_numpy()
    ratio(f"ratio to residents, {l}, trees, only where the State lists space", d.trees.to_numpy(float), f, P, m)

# trees per block group on heat or canopy rank, given residents, listed acres and county
q = d[el].copy()
for v in ("trees", "sites"):
    for x in ("r_heat", "r_canopy"):
        X = pd.concat([q[[x]] * 4, np.log(q["pop"]).rename("lp"), np.log1p(q.acres).rename("la"), (q.acres > 0).astype(float).rename("a0"), pd.get_dummies(q.county, drop_first=True, dtype=float)], axis=1)
        X = X.loc[:, X.columns[(X.abs().sum() > 0)]]
        g = q.groupby("county")[v].transform("sum") > 0
        X = X[g].loc[:, lambda z: z.nunique() > 1]
        f = sm.GLM(q[v][g].astype(float), sm.add_constant(X), family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(q.tract10[g])[0]})
        b, se = f.params[x], f.bse[x]
        put(f"times as many {v} per quarter of {x[2:]} rank, given residents, listed acres, county", np.exp(b), np.exp(b - 1.96 * se), np.exp(b + 1.96 * se), int(g.sum()))

# other ways to choose the same number of residents, State, heat target
T = P * d.lowinc.fillna(0).to_numpy() * hot
size = P[el].sum() / P.sum()
f = lambda m, x: (C @ agg(m * x)) / (C @ agg(x)) * 100
b0 = f(el, T)
for n, m in {"official map": el, "canopy alone": (d.r_canopy <= size).to_numpy(), "Tree Equity Score": (d.r_tes <= size).to_numpy(), "low income alone": (d.r_low <= size).to_numpy(),
             "official map and canopy below the county middle": el & (d.r_canopy <= .5).to_numpy(), "official map or canopy lowest quarter": el | low}.items():
    z = f(m, T)
    put(f"{n}: share of low-income residents of the hottest quarter", 100 * m @ T / T.sum(), *np.percentile(z, [2.5, 97.5]))
    put(f"{n}: minus official map", 100 * m @ T / T.sum() - 100 * el @ T / T.sum(), *np.percentile(z - b0, [2.5, 97.5]))
    put(f"{n}: size", 100 * m @ P / P.sum())
    put(f"{n}: share of all low-income residents", 100 * (m * d.lowinc.fillna(0)) @ P / (d.lowinc.fillna(0) @ P))
only = d.qualifying.fillna("").eq("Redlined").to_numpy()
put("only redlined: trees", d.trees[only].sum())
put("only redlined: sites", d.sites[only].sum())
put("only redlined: listed acres per 1,000 residents", 1000 * d.acres[only].sum() / P[only].sum())
put("other eligible in Baltimore City: listed acres per 1,000 residents", 1000 * d.acres[el & ~only & d.county.str.contains("Baltimore city", case=False)].sum() / P[el & ~only & d.county.str.contains("Baltimore city", case=False)].sum())
bc = el & ~only & d.county.str.contains("Baltimore city", case=False).to_numpy()
put("other eligible in Baltimore City: trees per 1,000", 1000 * d.trees[bc].sum() / P[bc].sum())
put("only redlined: share in Baltimore City", 100 * P[only & d.county.str.contains("Baltimore city", case=False)].sum() / P[only].sum())
put("correlation of canopy and heat ranks", d[["r_canopy", "r_heat"]].corr(method="spearman").iloc[0, 1])
bcity = d.county.str.contains("Baltimore city", case=False).to_numpy()
put("Baltimore City residents on eligible land", 100 * P[el & bcity].sum() / P[bcity].sum())
g = rank(d.assign(all=1), "heat", by="all")
h = (g >= .75).to_numpy()
ratio("ratio to residents, hottest quarter of the State, trees", d.trees.to_numpy(float), h, P, el)
# heat, canopy and the other tools ranked over the whole State instead of within counties, as the law's own thresholds are
z = d.assign(all=1, m=-d.lowinc.fillna(0))
sr = {k: rank(z, c, by="all").to_numpy() for k, c in (("canopy alone", "canopy"), ("Tree Equity Score", "tes"), ("low income alone", "m"))}
for lab, hh in (("State", h), ("county", hot)):
    TT = P * d.lowinc.fillna(0).to_numpy() * hh
    b0 = f(el, TT)
    put(f"hottest quarter by {lab}: official map reach", 100 * el @ TT / TT.sum(), *np.percentile(b0, [2.5, 97.5]))
    for k, v in sr.items():
        m = v <= size
        put(f"hottest quarter by {lab}: {k} ranked over the State, minus official map", 100 * m @ TT / TT.sum() - 100 * el @ TT / TT.sum(), *np.percentile(f(m, TT) - b0, [2.5, 97.5]))
    m = (d.r_canopy <= size).to_numpy()
    put(f"hottest quarter by {lab}: canopy alone ranked within county, minus official map", 100 * m @ TT / TT.sum() - 100 * el @ TT / TT.sum(), *np.percentile(f(m, TT) - b0, [2.5, 97.5]))
    m = el & (sr["canopy alone"] <= .5)
    put(f"hottest quarter by {lab}: official map and canopy below the State middle, minus official map", 100 * m @ TT / TT.sum() - 100 * el @ TT / TT.sum(), *np.percentile(f(m, TT) - b0, [2.5, 97.5]))
    put(f"hottest quarter by {lab}: official map and canopy below the State middle, size", 100 * m @ P / P.sum())
hs = h.astype(bool)
put("share of eligible residents in the hottest quarter of the State", 100 * P[el & hs].sum() / P[el].sum())
ratio("ratio to listed acres, hottest quarter of the State, trees", d.trees.to_numpy(float), hs, d.acres.to_numpy(), el)
for lab, hh in (("least hot half", d.r_heat.to_numpy() < .5), ("hottest quarter", hot)):
    put(f"eligible, {lab}: listed acres per 1,000 residents", 1000 * d.acres[el & hh].sum() / P[el & hh].sum())
    put(f"eligible, {lab}: trees per 1,000 residents", 1000 * d.trees[el & hh].sum() / P[el & hh].sum())
    put(f"eligible, {lab}: trees per listed acre", d.trees[el & hh].sum() / d.acres[el & hh].sum())
# canopy against each other tool at the size of the map, and the price of adding a canopy test
for lab, tt, sets in (("county", hot, {"canopy": d.r_canopy <= size, "Tree Equity Score": d.r_tes <= size, "low income": d.r_low <= size}), ("State", hs, {"canopy": sr["canopy alone"] <= size, "Tree Equity Score": sr["Tree Equity Score"] <= size, "low income": sr["low income alone"] <= size})):
    TT = P * d.lowinc.fillna(0).to_numpy() * tt
    a = np.asarray(sets["canopy"])
    for k, m in sets.items():
        put(f"reach, hottest quarter by {lab}: {k if k == 'Tree Equity Score' else k + ' alone'}", 100 * np.asarray(m) @ TT / TT.sum(), *np.percentile(f(np.asarray(m), TT), [2.5, 97.5]))
    for k in ("Tree Equity Score", "low income"):
        m = np.asarray(sets[k])
        put(f"hottest quarter by {lab}: canopy minus {k}", 100 * (a @ TT - m @ TT) / TT.sum(), *np.percentile(f(a, TT) - f(m, TT), [2.5, 97.5]))
for nm, m in (("county", el & (d.r_canopy <= .5).to_numpy()), ("State", el & (sr["canopy alone"] <= .5))):
    for v in ("acres", "trees", "sites"):
        put(f"official map and canopy below the {nm} middle: share of eligible land's {v} kept", 100 * d[v][m].sum() / d[v][el].sum())
    put(f"official map and canopy below the {nm} middle: share of eligible low-income residents kept", 100 * (P * d.lowinc.fillna(0))[m].sum() / (P * d.lowinc.fillna(0))[el].sum())
t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str})
put("tracts on the official map", (t.on2021 == 1).sum())
put("tracts with program trees", (t.sites > 0).sum())
put("trees in the largest ten block groups, percent", 100 * np.sort(d.trees)[-10:].sum() / d.trees.sum())
Q = d.qualifying.fillna("")
for k in ("High Unemployment", "Low Income", "Redlined"):
    m = (Q == k).to_numpy()
    put(f"qualify only through {k}: share of eligible residents", 100 * P[m].sum() / P[el].sum())
    put(f"qualify only through {k}: low-income share", 100 * (P * d.lowinc)[m].sum() / P[m].sum())
    put(f"qualify only through {k}: heat difference", (P * d.heat)[m].sum() / P[m].sum())
put("all urban residents: heat difference", (P * d.heat).sum() / P.sum())
pd.DataFrame(OUT, columns="name estimate lo hi n".split()).to_csv("md_program/checks.csv", index=False, float_format="%.4f")
