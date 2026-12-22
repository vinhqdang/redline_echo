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
d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str, "tract10": str})
d = d[d.canopy.notna() & d.heat.notna()].reset_index(drop=True)
d["hot"] = rank(d, "heat") >= .75

# Baltimore City
G = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["GEOID", "geometry"]].to_crs(26985)
m = G.merge(d[d.county.str.contains("Baltimore city", case=False)], left_on="GEOID", right_on="geoid")
H = gpd.read_file("data/md_program/holc.geojson").to_crs(26985)
H = gpd.clip(H.set_geometry(H.make_valid()), m.dissolve().make_valid())
only, red = m.qualifying.eq("Redlined"), m.qualifying.fillna("").str.contains("Redlined")
m["income"] = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid").income.reindex(m.tract10.astype(str)).to_numpy()
fig, ax = plt.subplots(1, 3, figsize=(7.1, 3.1))
B4 = ("#dbe9fb", "#9cc4f1", "#4a93e3", "#154f93")
P = [("How tracts qualify", [("#dddcd6", m.on2021 == 1, "other tests"), ("#8a8983", red & ~only, "redlining and another"), (ORANGE, only, "redlining only"), ("#ffffff", m.on2021 != 1, "not eligible")]),
     ("Median household income", [(B4[0], m.income < 40000, "under $40,000"), (B4[1], m.income.between(40000, 63603), "to $63,603"), (B4[2], m.income.between(63604, 99999), "to $100,000"), (B4[3], m.income >= 100000, "over $100,000")]),
     ("Program trees per 1,000 residents", [("#f0efec", m.trees == 0, "none")] + [(c, (1000 * m.trees / m["pop"]).between(a, b, inclusive="right"), t) for c, a, b, t in ((B4[1], 0, 5, "up to 5"), (B4[2], 5, 20, "to 20"), (B4[3], 20, 1e9, "over 20"))])]
edge = m[only].dissolve().boundary
for a, (t, L) in zip(ax, P):
    m.plot(ax=a, color="#f7f6f3", ec="#c3c2b7", lw=.15)
    for c, k, _ in L:
        m[k].plot(ax=a, color=c, ec="#c3c2b7" if c == "#ffffff" else "white", lw=.15)
    if t == "How tracts qualify":
        H.boundary.plot(ax=a, color=INK, lw=.5)
    else:
        edge.plot(ax=a, color=ORANGE, lw=1.1)
    a.legend(handles=[plt.Rectangle((0, 0), 1, 1, fc=c, ec="#c3c2b7", lw=.4) for c, *_ in L], labels=[x for *_, x in L], loc="lower left", frameon=False, fontsize=6.5, handlelength=1, bbox_to_anchor=(-.03, -.04))
    a.set_title(t, fontsize=8.5)
    a.set(xlim=m.total_bounds[[0, 2]], ylim=m.total_bounds[[1, 3]])
    a.axis("off")
fig.subplots_adjust(wspace=.04)
fig.savefig("paper/figs/baltimore.pdf", dpi=400)

# two goals at once, for ways that choose the same number of residents
K = pd.read_csv("md_program/checks.csv").set_index("name")
T = pd.read_csv("tree_law/transfer.csv")
T = T[(T.areas == "all") & (T.what == "reach")].set_index(["way", "target"])
fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.1))
W = [("Official map", "map 2021", "Maryland's tests", INK, (0, -13), "center"), ("Tree Equity Score 2026", "Tree Equity Score", "Tree Equity Score", MUTED, (0, -13), "center"),
     ("Low canopy", "low canopy", "low canopy", MUTED, (0, 8), "center"), ("Low income", "low income", "low income", MUTED, (0, -13), "center"),
     ("Low income and\nlow canopy", "low income and low canopy, mean rank", "mean rank", BLUE, (6, 6), "left")]
for a, j in zip(ax, (0, 1)):
    for n, k, v, c, o, ha in W:
        if j == 0:
            x, y = K.loc[f"{k}: all low-income"], K.loc[f"{k}: low-income in hottest quarter"]
        else:
            x, y = T.loc[(v, "all low-income")], T.loc[(v, "low-income, least shaded quarter")]
            n = "Maryland's tests" if n == "Official map" else n
            o = {"Tree Equity Score 2026": (0, -13), "Low canopy": (0, 8)}.get(n, o)
        a.plot([x.lo, x.hi], [y.estimate] * 2, color=c, lw=1, alpha=.5)
        a.plot([x.estimate] * 2, [y.lo, y.hi], color=c, lw=1, alpha=.5)
        a.scatter(x.estimate, y.estimate, s=46, color=c, ec="white", lw=1.2, zorder=3)
        a.annotate(n, (x.estimate, y.estimate), xytext=o, textcoords="offset points", ha=ha, fontsize=7.5, color=INK, linespacing=1.05)
    a.grid(color="#eceae5", lw=.6)
    a.set_axisbelow(True)
ax[0].set(xlim=(52, 88), ylim=(62, 103), title="Maryland, half of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nhottest quarter, % eligible")
ax[1].set(xlim=(68, 95), ylim=(74, 103), title="51 other urban areas, 69% eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nleast shaded quarter, % eligible")
for a in ax:
    a.title.set_fontsize(8.5)
fig.subplots_adjust(wspace=.28)
fig.savefig("paper/figs/goals.pdf")
