"""Figures for the paper, from results.csv, checks.csv, design_rules.csv and blockgroups.csv. Writes paper/figs/."""
import json
import os

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

from analyse import apply, clauses, load, maryland, rules

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, GREY, INK, MUTED = "#257de0", "#f47230", "#c3c2b7", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GREY,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "axes.linewidth": .6, "pdf.fonttype": 42, "savefig.bbox": "tight"})
os.makedirs("paper/figs", exist_ok=True)
D = load()
R = pd.read_csv("tree_law/results.csv").set_index(["test", "name", "quantity"])
short = json.load(open("tree_law/chosen.json"))["short"]

# 1. every rule
fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.3), sharey=True)
for a, d, t in ((ax[0], D[D.design], "Design areas (rules chosen here)"), (ax[1], D[~D.design], "Locked areas (opened once)")):
    c, P, T = clauses(d), d["pop"].to_numpy(float), d.target.to_numpy(float)
    ev = lambda s: (100 * s @ P / P.sum(), 100 * s @ T / T.sum())
    X = np.array([(*ev(apply(r, c)), any(x.startswith("canopy") for x in n)) for n, r in rules(list(c))])
    a.plot([0, 100], [0, 100], color=MUTED, lw=.8, ls=(0, (4, 3)))
    a.text(47, 41, "drawn at random", rotation=41, ha="center", va="top", color=MUTED, fontsize=7)
    for k, col, lab in ((1, BLUE, "with a tree clause"), (0, ORANGE, "without")):
        q = X[X[:, 2] == k]
        a.scatter(q[:, 0], q[:, 1], s=3, color=col, alpha=.35, lw=0, rasterized=True, label=lab)
    for s, m, lab, off in ((maryland(c), "s", "Maryland rule", (6, -12)), (apply(short, c), "o", "short rule", (-8, 10))):
        x, y = ev(s)
        a.scatter(x, y, s=48, marker=m, color=INK, ec="white", lw=1.2, zorder=5)
        a.annotate(lab, (x, y), xytext=off, textcoords="offset points", ha="left" if off[0] > 0 else "right", fontsize=8, fontweight="bold")
    a.set(title=t, xlim=(0, 100), ylim=(0, 101), xlabel="Residents made eligible (%)")
    a.title.set_fontsize(8.5)
ax[0].set_ylabel("Target residents reached (%)")
L = ax[1].legend(loc="lower right", frameon=False, markerscale=3, fontsize=7.5)
for h in L.legend_handles:
    h.set_alpha(1)
fig.savefig("paper/figs/rules.pdf", dpi=400)

# 2. ranking at equal size
names = ["expected need", "low canopy alone", "Tree Equity Score 2026", "low income alone", "social vulnerability", "HOLC grade"]
fig, a = plt.subplots(figsize=(5, 2.3))
for i, n in enumerate(names[::-1]):
    r = R.loc[("top 20%", n, "reach")]
    col = BLUE if n == "expected need" else MUTED
    a.plot([r.lo, r.hi], [i, i], color=col, lw=2, solid_capstyle="round")
    a.scatter(r.estimate, i, s=42, color=col, ec="white", lw=1.2, zorder=3)
    a.text(r.hi + 1.5, i, f"{r.estimate:.0f}", va="center", color=INK)
a.axvline(20, color=MUTED, lw=.8, ls=(0, (4, 3)))
a.text(20.6, 5.45, "random", color=MUTED, fontsize=7)
a.set_yticks(range(6), [n[0].upper() + n[1:] for n in names[::-1]])
a.set(xlim=(0, 85), xlabel="Target residents reached when 20% of residents are eligible (%)")
a.tick_params(axis="y", length=0)
fig.savefig("paper/figs/ranking.pdf")

# 3. where target residents live
g = ["A", "B", "C", "D", "mixed", "never graded"]
fig, a = plt.subplots(figsize=(5, 2.4))
for k, (t, col, lab) in enumerate((("where all residents live", GREY, "all residents"), ("where target residents live", BLUE, "target residents"))):
    v = [R.loc[(t, x, "share")].estimate for x in g]
    b = a.bar(np.arange(6) + (k - .5) * .38, v, .35, color=col, label=lab)
    a.bar_label(b, [f"{x:.0f}" for x in v], fontsize=7, padding=1.5, color=INK)
a.set_xticks(range(6), ["Grade A", "B", "C", "D", "Mixed", "Never graded"])
a.set(ylabel="Share of residents (%)", ylim=(0, 62))
a.tick_params(axis="x", length=0)
a.legend(frameon=False, loc="upper left")
fig.savefig("paper/figs/where.pdf")

# 4. one city: the locked municipality (over 200 block groups) whose sizes and reaches are closest to the pooled ones
d = D[~D.design].reset_index(drop=True)
c = clauses(d)
d["md"], d["sr"] = maryland(c), apply(short, c)
f = lambda q: pd.Series({"n": len(q), **{f"{k}{w}": 100 * q.loc[q[k], v].sum() / q[v].sum() for k in ("md", "sr") for w, v in (("size", "pop"), ("reach", "target"))}})
q = d.groupby("muni")[["pop", "target", "md", "sr"]].apply(f)
z = [R.loc[("rules", a, b)].estimate for a in ("Maryland rule", "short rule") for b in ("size", "reach")]
q["dist"] = ((q[["mdsize", "mdreach", "srsize", "srreach"]] - z) ** 2).sum(axis=1)
city = q[q.n > 200].dist.idxmin()
print(q[q.n > 200].nsmallest(4, "dist").round(1))
m = d[d.muni == city]
G = gpd.read_file(f"zip://data/tree_law/tes26/{m.st.iloc[0].lower()}.zip")[["GEOID", "geometry"]].to_crs(5070)
m = G.merge(m, left_on="GEOID", right_on="geoid")
fig, ax = plt.subplots(1, 3, figsize=(7.1, 3.1))
for a, on, col, t in ((ax[0], m.target > 0, ORANGE, "Least shaded quarter"), (ax[1], m.md, "#8a8983", "Eligible: Maryland rule"), (ax[2], m.sr, BLUE, "Eligible: short rule")):
    m.plot(ax=a, color="#f0efec", ec="white", lw=.15)
    m[on].plot(ax=a, color=col, ec="white", lw=.15)
    if (m.d_share >= .5).any():
        m[m.d_share >= .5].dissolve().boundary.plot(ax=a, color=INK, lw=.7)
    a.set_title(t, fontsize=8.5, y=1.02)
    a.set(xlim=m.total_bounds[[0, 2]], ylim=m.total_bounds[[1, 3]])
    a.axis("off")
print("map:", city)
fig.savefig("paper/figs/map.pdf", dpi=400)
