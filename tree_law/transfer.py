"""The equal-weight ranking found in Maryland, applied unchanged to cities elsewhere.

Written before it was run. The ranking (mean of the ranks of low income and low canopy) was thought of after seeing Maryland's results, so
Maryland cannot test it. Test: every urban area here except Baltimore and Washington. All ways make the same number of residents eligible as
Maryland's four tests do (redlining coded by tract, as the State does). It passes if it reaches more people than Maryland's tests AND more than
Tree Equity Score 2026, with 95% intervals above zero, on three targets: low-income residents of the least shaded quarter, all low-income
residents, all residents of the least shaded quarter. The same three with the hottest quarter are second. Writes transfer.csv.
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
law = c["income75"] | c["unemp1"] | c["housing"] | (d.d_share > .01).groupby(d.geoid.str[:11]).transform("max").to_numpy(bool)
size = P[law].sum() / P.sum()


def cut(score):
    score = np.where(np.isnan(score), np.nanmax(score), score)
    o = np.lexsort((np.random.default_rng(3).random(len(d)), score))
    m = np.zeros(len(d), bool)
    m[o[np.cumsum(P[o]) <= size * P.sum()]] = True
    return m


ways = {"Maryland's tests": law, "Tree Equity Score": cut(r["tes"]), "low canopy": cut(r["canopy"]), "low income": cut(r["low"]), "mean rank": cut(r["low"] + r["canopy"])}
hot = (cum_share(d, "heat") >= .75).to_numpy()
targets = {"low-income, least shaded quarter": P * li * d.dark, "all low-income": P * li, "all, least shaded quarter": P * d.dark, "low-income, hottest quarter": P * li * hot, "all, hottest quarter": P * hot}
u, un = pd.factorize(d.ua)
g = np.random.default_rng(4)
C = np.array([np.bincount(g.integers(0, len(un), len(un)), minlength=len(un)) for _ in range(5000)])
f = lambda m, x: 100 * (C @ np.bincount(u, m * x, len(un))) / (C @ np.bincount(u, x, len(un)))
out = []
print("urban areas", len(un), "municipalities", d.muni.nunique(), "residents, million", round(P.sum() / 1e6, 1), "size", round(100 * size, 1))
for half, keep in (("all", np.ones(len(d), bool)), ("design half", d.design.to_numpy()), ("other half", ~d.design.to_numpy())):
    for t, x in targets.items():
        x = np.asarray(x, float) * keep
        for k, m in ways.items():
            out.append((half, t, k, "reach", 100 * m @ x / x.sum(), *np.nanpercentile(f(m, x), [2.5, 97.5])))
        for k in ways:
            if k != "mean rank":
                out.append((half, t, "mean rank minus " + k, "difference", 100 * (ways["mean rank"] @ x - ways[k] @ x) / x.sum(), *np.nanpercentile(f(ways["mean rank"], x) - f(ways[k], x), [2.5, 97.5])))
o = pd.DataFrame(out, columns="areas target way what estimate lo hi".split())
o.to_csv("tree_law/transfer.csv", index=False, float_format="%.3f")
print(o[o.areas == "all"].round(1).to_string(index=False))
print(o[(o.areas != "all") & (o.what == "difference")].round(1).to_string(index=False))
