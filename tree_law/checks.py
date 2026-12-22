"""Checks on the locked-area result (run after analyse.py). Rules and curve stay as chosen. Writes tree_law/checks.csv."""
import json

import numpy as np
import pandas as pd

from analyse import Boot, apply, ci, clauses, cum_share, curve, load, maryland, scores, top_share

D = load()
fit = curve(D[D.design], ["canopy_rank"])
chosen = json.load(open("tree_law/chosen.json"))
short, wide = chosen["short"], chosen["chosen"]
rows = []


def run(name, d, target=None, md=None):
    d = d.reset_index(drop=True)
    B, c, P = Boot(d), clauses(d), d["pop"].to_numpy(float)
    T = (d.target if target is None else target(d)).to_numpy(float)
    m, s = maryland(c) if md is None else md(d, c), apply(short, c)
    h = apply(wide, c)
    base = c["income75"] | c["unemp1"] | c["housing"]
    need = d.lowinc.fillna(0) * fit.predict_proba(d[["canopy_rank"]].to_numpy())[:, 1]
    S = scores(d)
    w, t, g = (B.share(top_share(d, x, .2), T) for x in (need, S["Tree Equity Score 2026"], d.lowinc.fillna(0) * (d.goal - d.canopy).clip(lower=0)))
    for q, x in (("Maryland reach", B.share(m, T)), ("Maryland size", B.share(m, P)), ("short reach", B.share(s, T)), ("short size", B.share(s, P)),
                 ("chosen reach", B.share(h, T)), ("chosen minus Maryland, reach", B.share(h, T) - B.share(m, T)), ("chosen size", B.share(h, P)),
                 ("simple score, top 20%", B.share(top_share(d, d.lowinc.fillna(0) * ((d.canopy_rank <= .25) + 1e-6 * (1 - d.canopy_rank)), .2), T)),
                 ("low canopy alone, top 20%", B.share(top_share(d, -d.canopy, .2), T)), ("short minus Maryland, reach", B.share(s, T) - B.share(m, T)), ("redlining clause adds", B.share(m, T) - B.share(base & m, T)),
                 ("same number at random", 100 * B.sums((m & ~base) * P) * B.sums(~base * T) / B.sums(~base * P) / B.sums(T)),
                 ("expected need, top 20%", w), ("Tree Equity Score, top 20%", t), ("expected need minus Tree Equity Score", w - t),
                 ("expected need minus low income x canopy gap", w - g)):
        rows.append((name, q, *ci(x), len(d), d.ua.nunique()))


L = D[~D.design]
low = lambda d, col, q: d.low_n * (cum_share(d, col) <= q)
run("as in the plan", L)
run("canopy from Google imagery only", L[L.source.str.startswith("google")])
run("redlining clause: any 10% of area in D", L, md=lambda d, c: c["income75"] | c["unemp1"] | c["housing"] | (d.d_share >= .1).to_numpy())
run("redlining clause: grade in Tree Equity Score", L, md=lambda d, c: c["income75"] | c["unemp1"] | c["housing"] | (d.holc_tes == "D").to_numpy())
rho = L.groupby("muni")[["canopy", "veg15"]].apply(lambda g: g.canopy.corr(g.veg15, method="spearman"))
run("canopy and shade agree (rank correlation over 0.6)", L[L.muni.map(rho) > .6])
run("canopy and shade disagree (0.6 or less)", L[L.muni.map(rho) <= .6])
run("canopy gap", L, lambda d: d.low_n * (d.goal - d.canopy).clip(lower=0))
run("all low-income residents", L, lambda d: d.low_n)
run("least shaded half", L, lambda d: low(d, "veg15", .5))
run("least shaded fifth", L, lambda d: low(d, "veg15", .2))
run("least shaded third", L, lambda d: low(d, "veg15", 1 / 3))
run("tree shade under 5% of area", L, lambda d: d.low_n * (d.veg15 < (5 if d.veg15.max() > 1 else .05)))
run("total shade, buildings included", L, lambda d: low(d, "tot15", .25))
run("hottest quarter", L, lambda d: d.low_n * (cum_share(d, "heat") >= .75))
run("least shaded quarter and hottest half", L, lambda d: low(d, "veg15", .25) * (cum_share(d, "heat") >= .5))
run("all residents, not only low income", L, lambda d: d["pop"] * d.dark)
run("residents of colour", L, lambda d: d["pop"] * d.poc.fillna(0) * d.dark)
run("without the largest city", L[L.muni != L.groupby("muni")["pop"].sum().idxmax()])
even = L.copy()
even["pop"] = even["pop"] / even.groupby("muni")["pop"].transform("sum") * 1e5
even["low_n"], even["target"] = even["pop"] * even.lowinc.fillna(0), even["pop"] * even.lowinc.fillna(0) * even.dark
run("every municipality counts the same", even)
run("graded land only", L[L[["a_share", "b_share", "c_share", "d_share"]].sum(axis=1) >= .5])
run("Baltimore (design area)", D[D.muni == "Baltimore, MD"])
R = pd.DataFrame(rows, columns="check quantity estimate lo hi n urban_areas".split())
R.to_csv("tree_law/checks.csv", index=False, float_format="%.3f")
print(R.pivot(index="check", columns="quantity", values="estimate").loc[R.check.unique()].round(1).to_string())
print(R[R.quantity.str.contains("minus|adds")].round(1).to_string(index=False))
c = clauses(L.reset_index(drop=True)); d = L.reset_index(drop=True)
r = pd.read_csv("tree_law/design_rules.csv"); r = r[~r.rule.str.contains("canopy")]
P, T = d["pop"].to_numpy(float), d.target.to_numpy(float)
for k in (33, 50, 65):
    b = r[r["size"] <= k].nlargest(1, "reach").iloc[0]; s = apply(b.rule, c)
    print(f"best rule without trees, size <= {k} in design: {b.rule}; locked reach {100 * s @ T / T.sum():.1f}, size {100 * s @ P / P.sum():.1f}")
a = apply(short, c); m = maryland(c); print("m residents eligible", (m @ P / 1e6).round(2), (a @ P / 1e6).round(2), "| housing adds to canopy_low30: reach", (100 * (a & ~c["canopy_low30"]) @ T / T.sum()).round(1))
# the redlining clause against chance, and results city by city
B = Boot(d)
m0 = c["income75"] | c["unemp1"] | c["housing"]
only = m & ~m0
gain, rand = 100 * B.sums(only * T) / B.sums(T), 100 * B.sums(only * P) * B.sums(~m0 * T) / B.sums(~m0 * P) / B.sums(T)
print("redlining clause minus chance: %.2f [%.2f, %.2f]" % ci(gain - rand))
print("eligible only through grade D: %.2f m residents, low income %.1f%%, in least shaded quarter %.1f%%" % (
    only @ P / 1e6, 100 * only @ (P * d.lowinc.fillna(0)) / (only @ P), 100 * only @ (P * d.dark) / (only @ P)))
need = d.lowinc.fillna(0) * fit.predict_proba(d[["canopy_rank"]].to_numpy())[:, 1]
S = scores(d)
W = {"need": top_share(d, need, .2), **{k: top_share(d, v, .2) for k, v in S.items()}}
for g in ("ua", "muni"):
    t = pd.DataFrame({"T": T, "short": a * T, "md": m * T, **{k: w * T for k, w in W.items()}}).groupby(d[g]).sum()
    t = t[t["T"] > 0].div(t["T"], axis=0) * 100
    print(f"{len(t)} {g}: short rule reaches at least as many as Maryland in {(t.short >= t.md).sum()}; expected need above Tree Equity Score in {(t.need > t['Tree Equity Score 2026']).sum()}, "
          f"above every comparator in {(t.need > t[list(S)].max(axis=1)).sum()}")
# where people live, with block groups split by how much of their area was graded
gs = d[["a_share", "b_share", "c_share", "d_share"]]
tot = gs.sum(axis=1)
lab = np.select([tot <= 0, tot < .5, *[gs[k] >= .5 for k in gs]], ["none graded", "under half graded", "A", "B", "C", "D"], "mixed")
w = pd.DataFrame({"residents": P, "target": T}).groupby(lab).sum()
w = 100 * w / w.sum()
print(w.round(1))
w.to_csv("tree_law/where.csv", float_format="%.2f", index_label="grade")
B2 = Boot(d)
for k, v in (("no graded land", tot <= 0), ("no D land", d.d_share <= 0)):
    print("target residents in block groups with", k, "%.1f [%.1f, %.1f]" % ci(100 * B2.sums(v * T) / B2.sums(T)))
print("target residents on land of each grade, by area:", (100 * gs.mul(T, axis=0).sum() / T.sum()).round(1).to_dict())
for n, r in (("canopy_low50", c["canopy_low50"]), ("canopy_low50 or canopy_goal60", c["canopy_low50"] | c["canopy_goal60"])):
    print(n, "reach %.1f [%.1f, %.1f]" % ci(100 * B2.sums(r * T) / B2.sums(T)), "size %.1f" % (100 * r @ P / P.sum()), "| D adds", round(100 * ((r | c["D"]) & ~r) @ T / T.sum(), 2),
          "to size", round(100 * ((r | c["D"]) & ~r) @ P / P.sum(), 2))
# the statute as the State maps it: a whole tract counts if any grade D land touches it
td = (d.d_share > .01).groupby(d.geoid.str[:11]).transform("max").to_numpy(bool)
mt, sm_, alone = m0 | td, c["canopy_low50"] | c["unemp1.5"], (d.canopy_rank <= .655).to_numpy()
R = lambda z, x: 100 * B.sums(z * x) / B.sums(x)
print("tract coding: reach %.1f [%.1f, %.1f]" % ci(R(mt, T)), "size %.1f [%.1f, %.1f]" % ci(R(mt, P)), "| clause adds %.1f [%.1f, %.1f]" % ci(R(mt, T) - R(m0, T)),
      "chance %.1f [%.1f, %.1f]" % ci(100 * B.sums((mt & ~m0) * P) * B.sums(~m0 * T) / B.sums(~m0 * P) / B.sums(T)))
for n, z in (("canopy lowest half or high unemployment", sm_), ("canopy alone, 65.5% of residents", alone)):
    print(n, "minus tract coding %.1f [%.1f, %.1f]" % ci(R(z, T) - R(mt, T)), "size %.1f [%.1f, %.1f]" % ci(R(z, P) - R(mt, P)), "| reach %.1f [%.1f, %.1f]" % ci(R(z, T)), "minus main coding %.1f [%.1f, %.1f]" % ci(R(z, T) - R(m, T)))
rho = d.groupby("muni")[["canopy", "veg15"]].apply(lambda g: g.canopy.corr(g.veg15, method="spearman"))
print("canopy and shade, rank correlation within municipality: median %.2f, weighted by residents %.2f" % (rho.median(), np.average(rho, weights=d.groupby("muni")["pop"].sum().reindex(rho.index))))
