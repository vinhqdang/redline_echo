"""Figures on the Maryland program. Writes paper/figs/."""
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

from analyse import rank

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, GREY, INK, MUTED, PALE = "#257de0", "#f47230", "#8a8983", "#191919", "#52514e", "#f0efec"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c3c2b7", "axes.linewidth": .6,
                     "xtick.color": MUTED, "ytick.color": INK, "pdf.fonttype": 42, "savefig.bbox": "tight"})
d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str})
d = d[d.canopy.notna() & d.heat.notna()].reset_index(drop=True)
z = d.assign(all=1)
d["hq"], d["cs"] = np.minimum((rank(d, "heat") * 4).astype(int), 3), rank(z, "canopy", by="all")
d["hs"] = rank(z, "heat", by="all")
d["acres"] = pd.read_csv("md_program/space.csv", dtype={"geoid": str}).set_index("geoid").acres.reindex(d.geoid).fillna(0).to_numpy()
el = d.on2021 == 1

# Baltimore City
G = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["GEOID", "geometry"]].to_crs(26985)
m = G.merge(d[d.county.str.contains("Baltimore city", case=False)], left_on="GEOID", right_on="geoid")
H = gpd.read_file("data/md_program/holc.geojson").to_crs(26985)
H = gpd.clip(H.set_geometry(H.make_valid()), m.dissolve().make_valid())
only = m.qualifying.eq("Redlined")
fig, ax = plt.subplots(1, 4, figsize=(7.1, 2.5))
P = [("Hottest quarter of\nthe State's residents", [(m.hs >= .75, ORANGE)]), ("On the official map\n(dark: redlining only)", [(m.on2021 == 1, "#b9b8b1"), (only, INK)]),
     ("Canopy below the middle\nof the State", [(m.cs <= .5, BLUE)]), ("Program trees per\n1,000 residents", None)]
for a, (t, L) in zip(ax, P):
    m.plot(ax=a, color=PALE, ec="white", lw=.1)
    if L:
        for k, c in L:
            m[k].plot(ax=a, color=c, ec="white", lw=.1)
    else:
        k = 1000 * m.trees / m["pop"]
        for lo, hi, c in ((0, 5, "#b7d3f6"), (5, 20, "#6ba7ea"), (20, 1e9, "#154f93")):
            m[(k > lo) & (k <= hi)].plot(ax=a, color=c, ec="white", lw=.1)
        a.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in (PALE, "#b7d3f6", "#6ba7ea", "#154f93")], labels=["0", "up to 5", "5 to 20", "over 20"], loc="lower left", frameon=False, fontsize=6, handlelength=1, bbox_to_anchor=(-.02, -.06))
    H.boundary.plot(ax=a, color=INK if L else GREY, lw=.5)
    a.set_title(t, fontsize=7.5, y=1.01)
    a.set(xlim=m.total_bounds[[0, 2]], ylim=m.total_bounds[[1, 3]])
    a.axis("off")
fig.subplots_adjust(wspace=.06)
fig.savefig("paper/figs/baltimore.pdf", dpi=400)

# reach of each way to choose half of the residents
K = pd.read_csv("md_program/checks.csv").set_index("name")
fig, ax = plt.subplots(1, 2, figsize=(7.1, 1.8), sharey=True)
for a, lab, t in ((ax[0], "county", "Hottest quarter of each county"), (ax[1], "State", "Hottest quarter of the State")):
    base = K.loc[f"hottest quarter by {lab}: official map reach"]
    rows = [("Official map", None), ("Tree Equity Score 2026", "Tree Equity Score"), ("Low income", "low income alone"), ("Low canopy", "canopy alone")]
    for i, (n, k) in enumerate(rows[::-1]):
        if k is None:
            e, l, h = base.estimate, base.lo, base.hi
        else:
            r = K.loc[f"reach, hottest quarter by {lab}: {k}"]
            e, l, h = r.estimate, r.lo, r.hi
        c = BLUE if n == "Low canopy" else MUTED
        a.plot([l, h], [i, i], color=c, lw=2, solid_capstyle="round")
        a.scatter(e, i, s=40, color=c, ec="white", lw=1.2, zorder=3)
        a.annotate(f"{e:.0f}", (e, i), xytext=(0, 6), textcoords="offset points", ha="center", color=INK, fontsize=7.5)
    a.axvline(50, color=MUTED, lw=.8, ls=(0, (4, 3)))
    a.set(xlim=(45, 101), ylim=(-.5, 3.7))
    a.set_title(t, fontsize=8.5)
    a.set_yticks(range(4), [n for n, _ in rows[::-1]])
    a.tick_params(axis="y", length=0)
fig.supxlabel("Low-income residents of the hottest quarter who are eligible (%)", fontsize=8, y=-.12)
ax[0].text(50.8, 3.45, "random", fontsize=7, color=MUTED)
fig.savefig("paper/figs/reach.pdf")

# trees, space and trees per acre by heat
g = d[el].groupby("hq")[["pop", "trees", "acres"]].sum()
fig, ax = plt.subplots(1, 3, figsize=(7.1, 1.9))
for a, v, t in zip(ax, (1000 * g.trees / g["pop"], 1000 * g.acres / g["pop"], g.trees / g.acres), ("Trees per 1,000 residents", "Listed acres per 1,000 residents", "Trees per listed acre")):
    b = a.bar(range(4), v, .62, color=[GREY] * 3 + [ORANGE])
    a.bar_label(b, [f"{x:.1f}" for x in v], fontsize=7.5, padding=2, color=INK)
    a.set_xticks(range(4), ["Coolest", "2", "3", "Hottest"])
    a.set_title(t, fontsize=8.5, pad=12)
    a.set_yticks([])
    a.spines["left"].set_visible(False)
    a.tick_params(axis="x", length=0)
    print(t, v.round(2).tolist())
fig.supxlabel("Quarter of the county's residents by surface temperature", fontsize=8, y=-.07)
fig.savefig("paper/figs/space.pdf")
