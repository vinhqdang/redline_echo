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
A = gpd.read_file("data/md_program/map2021.geojson").to_crs(26985)
A["geometry"] = A.make_valid()
A = gpd.clip(A[A.Qualifying.str.contains("Redlined")], m.dissolve().make_valid())
m["income"] = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid").income.reindex(m.tract10.astype(str)).to_numpy()
fig, ax = plt.subplots(2, 2, figsize=(7.1, 8.2))
ax = ax.ravel()
ax[3].axis("off")
B4 = ("#dbe9fb", "#9cc4f1", "#4a93e3", "#154f93")
P = [("How land qualifies", [("#c4c2ba", m.e_any > .5, "income or unemployment"), ("#6b6a65", A.Qualifying.ne("Redlined"), "redlining and another"), (ORANGE, A.Qualifying.eq("Redlined"), "redlining only"), ("#ffffff", m.e_any <= .5, "not eligible")]),
     ("Median household income", [(B4[0], m.income < 40000, "under $40,000"), (B4[1], m.income.between(40000, 63603), r"\$40,000 to \$63,603"), (B4[2], m.income.between(63604, 99999), r"\$63,604 to \$100,000"), (B4[3], m.income >= 100000, "over $100,000"), ("#f7f6f3", m.income.isna(), "no estimate")]),
     ("Program trees per 1,000 residents", [("#e4e2dc", m.trees == 0, "none")] + [(c, (1000 * m.trees / m["pop"]).between(a, b, inclusive="right"), t) for c, a, b, t in ((B4[1], 0, 5, "up to 5"), (B4[2], 5, 20, "5 to 20"), (B4[3], 20, 1e9, "over 20"))])]
edge = A[A.Qualifying.eq("Redlined")].dissolve().boundary
for a, (t, L) in zip(ax, P):
    m.plot(ax=a, color="#f7f6f3", ec="#c3c2b7", lw=.15)
    for c, k, _ in L:
        (m if len(k) == len(m) else A)[k].plot(ax=a, zorder=1 if len(k) == len(m) else 3, color=c, ec="#c3c2b7" if c == "#ffffff" else "white", lw=.15)
    if t != "How land qualifies":
        edge.plot(ax=a, color=ORANGE, lw=1.1)
    n = [x[0] for x in P].index(t)
    g = ax[3].legend(handles=[plt.Rectangle((0, 0), 1, 1, fc=c, ec="#c3c2b7", lw=.4) for c, *_ in L], labels=[x for *_, x in L], title=t, loc="upper left", bbox_to_anchor=(.12, .99 - (0, .27, .59)[n]),
                     frameon=False, fontsize=8, title_fontsize=8.5, alignment="left", handlelength=1.2)
    if n < 2:
        ax[3].add_artist(g)
    m.dissolve().boundary.plot(ax=a, color="#8a8983", lw=.6, zorder=5)
    a.set_title(t, fontsize=8.5)
    a.set(xlim=m.total_bounds[[0, 2]], ylim=m.total_bounds[[1, 3]])
    a.axis("off")
x0, y0, x1, _ = m.total_bounds
ax[0].plot([x0 + 500, x0 + 5500], [y0 + 1500] * 2, color=INK, lw=1.2)
ax[0].text(x0 + 3000, y0 + 1800, "5 km", ha="center", fontsize=8)
ax[0].annotate("N", (x0 + 3000, y0 + 5800), (x0 + 3000, y0 + 3400), ha="center", fontsize=8, arrowprops=dict(arrowstyle="->", lw=.9))
fig.subplots_adjust(wspace=.02, hspace=.06)
fig.savefig("paper/figs/Figure_2.pdf", dpi=400)

# two goals at once, for ways that choose the same number of residents
K = pd.read_csv("md_program/checks.csv").set_index("name")
T = pd.read_csv("tree_law/transfer.csv")
T = T[(T.unit == "tracts") & (T.areas == "all") & (T.what == "reach")].set_index(["way", "target"])
fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.1))
W = [("Map of 2021", "map 2021", "Maryland's tests", INK, (7, -10), "left"), ("Tree Equity\nScore 2026", "Tree Equity Score", "Tree Equity Score", MUTED, (-7, -21), "right"),
     ("Low canopy", "low canopy", "low canopy", MUTED, (-6, 6), "right"), ("Low income", "low income", "low income", MUTED, (7, -10), "left"),
     ("Equal-weight ranking\n(income, canopy)", "equal weight", "equal weight", BLUE, (7, 6), "left")]
for a, j in zip(ax, (0, 1)):
    for n, k, v, c, o, ha in W:
        if j == 0:
            x, y = K.loc[f"tracts | {k} | all low-income"], K.loc[f"tracts | {k} | low-income in hottest quarter"]
        else:
            x, y = T.loc[(v, "all low-income")], T.loc[(v, "low-income, least shaded quarter")]
            n = "Maryland's tests" if n == "Map of 2021" else n
        a.plot([x.lo, x.hi], [y.estimate] * 2, color=c, lw=1, alpha=.5)
        a.plot([x.estimate] * 2, [y.lo, y.hi], color=c, lw=1, alpha=.5)
        a.scatter(x.estimate, y.estimate, s=46, color=c, ec="white", lw=1.2, zorder=3)
        a.annotate(n, (x.estimate, y.estimate), xytext=o, textcoords="offset points", ha=ha, fontsize=7.5, color=INK, linespacing=1.05)
    a.grid(color="#eceae5", lw=.6)
    a.set_axisbelow(True)
ax[0].set(xlim=(43, 86), ylim=(64, 100), title="Maryland, 48.3% of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nhottest quarter, % eligible")
ax[1].set(xlim=(58, 92), ylim=(74, 100), title="51 other urban areas, 64.5% of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nleast shaded quarter, % eligible")
for a in ax:
    a.title.set_fontsize(8.5)
fig.subplots_adjust(wspace=.3)
fig.savefig("paper/figs/Figure_1.pdf")
