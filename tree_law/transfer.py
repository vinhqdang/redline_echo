"""The equal-weight ranking found in Maryland, applied unchanged to cities elsewhere.

Written before it was run. The ranking (mean of the ranks of low income and low canopy) was thought of after seeing Maryland's results, so
Maryland cannot test it. Test: every urban area here except Baltimore and Washington. All ways make the same number of residents eligible as
Maryland's four tests do (redlining coded by tract, as the State does). It passes if it reaches more people than Maryland's tests AND more than
Tree Equity Score 2026, with 95% intervals above zero, on three targets: low-income residents of the least shaded quarter, all low-income
residents, all residents of the least shaded quarter. The same three with the hottest quarter are second. Writes transfer.csv.

Changed after the first run (commit db0e2ce). 1. The State makes only the D land eligible and not its tract, so D now counts by area; the first
run counted whole tracts. 2. The law chooses tracts, the ranking chose block groups, which are finer. The main comparison now ranks tracts on
canopy and on the tract median income that Maryland's income test uses; the comparison of block groups is kept, with the first correction.
3. Added last: every municipality keeps the share of residents it has
under Maryland's tests. Washington, D.C. is not in these data.
"""
import numpy as np
import pandas as pd

from analyse import clauses, cum_share, load

d = load()
d = d[~d.ua.str.contains("Baltimore|Washington")].reset_index(drop=True)
c = clauses(d)
P, li = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy()
d["m"] = -li
r = {k: cum_share(d, v).to_numpy() for k, v in (("canopy", "canopy"), ("low", "m"), ("tes", "tes"))}
fix = c["income75"] | c["unemp1"] | c["housing"]
law = np.maximum(fix, d.d_share.fillna(0))
size = P @ law / P.sum()


def cut(score, p):
    score = np.where(np.isnan(score), np.nanmax(score), score)
    o = np.lexsort((np.random.default_rng(3).random(len(p)), score))
    m = np.zeros(len(p))
    m[o[np.cumsum(p[o]) <= size * p.sum()]] = 1
    return m


# parts of tracts within a municipality
v, vn = pd.factorize(d.geoid.str[:11] + d.muni)
mean = lambda x: np.bincount(v, np.nan_to_num(x) * P) / np.maximum(np.bincount(v, P * ~np.isnan(x)), 1e-9)
T = pd.DataFrame({"muni": d.groupby(v).muni.first(), "pop": np.bincount(v, P), "canopy": mean(d.canopy.to_numpy()), "tes": mean(d.tes.to_numpy()), "income": d.groupby(v).inc_ratio.first(), "m": mean(-li)})
T["geoid"] = vn
q = {k: cum_share(T, k).to_numpy() for k in ("canopy", "tes", "income", "m")}
q["income"] = np.where(T.income.isna(), q["m"], cum_share(T.assign(income=T.income.fillna(T.income.max())), "income"))
p = T["pop"].to_numpy()
units = {"tracts": {"Maryland's tests": law, "Tree Equity Score": cut(q["tes"], p)[v], "low canopy": cut(q["canopy"], p)[v], "low income": cut(q["income"], p)[v], "equal weight": cut(q["income"] + q["canopy"], p)[v]},
         "block groups": {"Maryland's tests": law, "Tree Equity Score": cut(r["tes"], P), "low canopy": cut(r["canopy"], P), "low income": cut(r["low"], P), "equal weight": cut(r["low"] + r["canopy"], P)}}
hot = (cum_share(d, "heat") >= .75).to_numpy()
targets = {"low-income, least shaded quarter": P * li * d.dark, "all low-income": P * li, "all, least shaded quarter": P * d.dark, "low-income, hottest quarter": P * li * hot, "all, hottest quarter": P * hot,
           "residents of color, hottest quarter": P * d.poc.fillna(0).to_numpy() * hot}
u, un = pd.factorize(d.ua)
g = np.random.default_rng(4)
C = np.array([np.bincount(g.integers(0, len(un), len(un)), minlength=len(un)) for _ in range(5000)])
f = lambda m, x: 100 * (C @ np.bincount(u, m * x, len(un))) / (C @ np.bincount(u, x, len(un)))
out = []
print("urban areas", len(un), "municipalities", d.muni.nunique(), "residents, million", round(P.sum() / 1e6, 1), "size", round(100 * size, 1))
# the version found last in Maryland: every municipality keeps the share of residents it has under Maryland's tests
tie = np.random.default_rng(3).random(len(p))


def by_muni(z):
    out = np.zeros(len(p))
    want = pd.Series(P * law).groupby(d.muni.to_numpy()).sum()
    for g, i in T.reset_index(drop=True).groupby("muni").indices.items():
        i = i[np.lexsort((tie[i], z[i]))]
        out[i] = np.clip((want[g] - (np.cumsum(p[i]) - p[i])) / np.maximum(p[i], 1), 0, 1)
    return out[v]


units["tracts, same share per municipality"] = {"Maryland's tests": law, "Tree Equity Score": by_muni(q["tes"]), "low canopy": by_muni(q["canopy"]), "low income": by_muni(q["income"]), "equal weight": by_muni(q["income"] + q["canopy"])}
for unit, ways in units.items():
    for k, m in ways.items():
        out.append((unit, "all", "size", k, "reach", 100 * m @ P / P.sum(), np.nan, np.nan))
    for half, keep in (("all", np.ones(len(d), bool)), ("design half", d.design.to_numpy()), ("other half", ~d.design.to_numpy())):
        for t, x in targets.items():
            x = np.asarray(x, float) * keep
            for k, m in ways.items():
                out.append((unit, half, t, k, "reach", 100 * m @ x / x.sum(), *np.nanpercentile(f(m, x), [2.5, 97.5])))
            for k in ways:
                if k != "equal weight":
                    out.append((unit, half, t, k, "equal weight minus this", 100 * (ways["equal weight"] - ways[k]) @ x / x.sum(), *np.nanpercentile(f(ways["equal weight"], x) - f(ways[k], x), [2.5, 97.5])))
# hot places within urban areas, or over all of them, in place of within municipalities
for lab, by in (("urban areas", d.ua), ("all areas", pd.Series(1, d.index))):
    z = d.assign(muni=by.to_numpy())
    hq = (cum_share(z, "heat") >= .75).to_numpy()
    for n, x in ((f"low-income, hottest quarter within {lab}", P * li * hq), (f"all, hottest quarter within {lab}", P * hq)):
        x, ways = np.asarray(x, float), units["tracts"]
        for k, m in ways.items():
            out.append(("tracts", "all", n, k, "reach", 100 * m @ x / x.sum(), *np.nanpercentile(f(m, x), [2.5, 97.5])))
            if k != "equal weight":
                e = ways["equal weight"]
                out.append(("tracts", "all", n, k, "equal weight minus this", 100 * (e - m) @ x / x.sum(), *np.nanpercentile(f(e, x) - f(m, x), [2.5, 97.5])))
o = pd.DataFrame(out, columns="unit areas target way what estimate lo hi".split())
o.to_csv("tree_law/transfer.csv", index=False, float_format="%.3f")
z = o[o.areas == "all"].assign(v=[f"{a:.1f} [{b:.1f}, {c:.1f}]" for a, b, c in zip(o[o.areas == "all"].estimate, o[o.areas == "all"].lo, o[o.areas == "all"].hi)])
for k, g in z.groupby(["unit", "what"], sort=False):
    print(k, "\n", g.pivot(index="target", columns="way", values="v").to_string())
print("municipal shares equal-weight, spread", np.round(np.percentile(pd.Series(units["tracts"]["equal weight"] * P).groupby(d.muni).sum() / d.groupby("muni")["pop"].sum(), [10, 50, 90]), 2))
print("block groups with canopy from other products", round(100 * (~d.source.astype(str).str.contains("google")).mean(), 1))
