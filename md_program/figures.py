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
fig.savefig("paper/figs/Figure_5.pdf", dpi=400)

# two goals at once, for ways that choose the same number of residents
K = pd.read_csv("md_program/checks.csv").set_index("name")
T = pd.read_csv("tree_law/transfer.csv")
T = T[(T.unit == "tracts") & (T.areas == "all") & (T.what == "reach")].set_index(["way", "target"])
N = pd.read_csv("tree_law/newareas.csv")
N = N[N.areas == "new areas"].set_index(["way", "group"])
fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.1))
f51, a51 = plt.subplots(figsize=(3.8, 3.1))
W = [("Map of 2021", "map 2021", "Maryland's tests", INK, (7, -10), "left"), ("Tree Equity\nScore 2026", "Tree Equity Score", "Tree Equity Score", MUTED, (-7, -21), "right"),
     ("Low canopy", "low canopy", "low canopy", MUTED, (-6, 6), "right"), ("Low income", "low income", "low income", MUTED, (7, -10), "left"),
     ("Income and canopy,\nplaces free", "equal weight", "equal weight", BLUE, (-7, 5), "right")]
R = pd.read_csv("md_program/revision_reach.csv").set_index("group")
for a, j in ((ax[0], 0), (ax[1], 1), (a51, 2)):
    for n, k, v, c, o, ha in W:
        if j == 0:
            x, y = K.loc[f"tracts | {k} | all low-income"], K.loc[f"tracts | {k} | low-income in hottest quarter"]
        else:
            x, y = (N.loc[(v, "all low-income")], N.loc[(v, "low-income, hottest quarter")]) if j == 1 else (T.loc[(v, "all low-income")], T.loc[(v, "low-income, least shaded quarter")])
            n = "Maryland's tests" if n == "Map of 2021" else n
            if k == "equal weight":
                n, o, ha = ("Income and canopy,\nmunicipal shares kept", (-2, 13), "center") if j == 1 else ("Income and\ncanopy", (7, 5), "left")
                c = ORANGE if j == 1 else c
        a.plot([x.lo, x.hi], [y.estimate] * 2, color=c, lw=1, alpha=.5)
        a.plot([x.estimate] * 2, [y.lo, y.hi], color=c, lw=1, alpha=.5)
        a.scatter(x.estimate, y.estimate, s=46, color=c, ec="white", lw=1.2, zorder=3)
        a.annotate(n, (x.estimate, y.estimate), xytext=o, textcoords="offset points", ha=ha, fontsize=7.5, color=INK, linespacing=1.05)
    if j == 0:
        x, y = R.loc["all low-income"], R.loc["low-income, hot in county"]
        a.plot([x.lo, x.hi], [y.estimate] * 2, color=ORANGE, lw=1, alpha=.6)
        a.plot([x.estimate] * 2, [y.lo, y.hi], color=ORANGE, lw=1, alpha=.6)
        a.scatter(x.estimate, y.estimate, s=50, marker="D", color=ORANGE, ec="white", lw=1.2, zorder=3)
        a.annotate("Income and canopy,\ncounty shares kept", (x.estimate, y.estimate), xytext=(8, 5), textcoords="offset points", fontsize=7.5, color=INK, linespacing=1.05)
    a.grid(color="#eceae5", lw=.6)
    a.set_axisbelow(True)
ax[0].set(xlim=(43, 92), ylim=(64, 100), title="Maryland, 48.3% of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nhottest quarter, % eligible")
e_, u_ = N.loc[("Maryland's tests", "size"), "estimate"], pd.read_csv("tree_law/newareas_by_area.csv").set.eq("new areas").sum()
ax[1].set(xlim=(43, 92), ylim=(64, 100), title=f"{u_} new urban areas, {e_:.1f}% of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nhottest quarter, % eligible")
a51.set(xlim=(58, 92), ylim=(74, 100), title="51 urban areas, 64.5% of residents eligible", xlabel="Of all low-income residents, % eligible", ylabel="Of low-income residents of the\nleast shaded quarter, % eligible")
for a in (*ax, a51):
    a.title.set_fontsize(8.5)
f51.savefig("paper/figs/goals51.pdf")
fig.subplots_adjust(wspace=.3)
fig.savefig("paper/figs/Figure_1.pdf")

# who gains and who loses, over the State
C = pd.read_csv("md_program/revision_change.csv", dtype={"geoid": str})
g = G.merge(C, left_on="GEOID", right_on="geoid")
g["geometry"] = g.simplify(25)
a_, b_ = g["map"] >= .5, g["rule"] >= .5
L = [("eligible on both", a_ & b_, "#a9a79f"), ("eligible on neither", ~a_ & ~b_, "#ecebe6"), ("gains eligibility", ~a_ & b_, BLUE), ("loses eligibility", a_ & ~b_, ORANGE)]
cty = gpd.read_file("zip://data/md_program/tracts2019.zip")[["COUNTYFP", "geometry"]].to_crs(26985)
cty["geometry"] = cty.simplify(60).make_valid()
cty = cty.dissolve("COUNTYFP")
fig, ax = plt.subplots(2, 1, figsize=(7.1, 8.6), height_ratios=(1, 1.25))
for a, w in zip(ax, (.05, .1)):
    cty.plot(ax=a, color="white", ec="#c3c2b7", lw=.4)
    for _, k, c in L:
        g[k].plot(ax=a, color=c, ec="none")
    cty.boundary.plot(ax=a, color="#8a8983", lw=.45)
    a.axis("off")
x0, y0, x1, y1 = 376000, 112000, 460000, 198000
ax[1].set(xlim=(x0 - 22000, x1 + 22000), ylim=(y0, y1))
ax[0].plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], color=INK, lw=.8)
ax[0].set_title("Maryland", fontsize=8.5)
ax[1].set_title("Baltimore and Washington suburbs (box above)", fontsize=8.5)
for a, n, xx, yy in ((ax[0], 50, 290000, 60000), (ax[1], 10, x0 - 19000, y0 + 5000)):
    a.plot([xx, xx + n * 1000], [yy] * 2, color=INK, lw=1.2)
    a.text(xx + n * 500, yy + (y1 - y0) * (.012 if n == 10 else .03), f"{n} km", ha="center", fontsize=8)
for n, x, y in (("Baltimore City", 433500, 181000), ("Montgomery", 388000, 173000), ("Prince George's", 418500, 131000), ("Howard", 408500, 172500), ("Anne Arundel", 440500, 143000), ("Baltimore County", 421500, 193500)):
    ax[1].text(x, y, n, fontsize=7.5, ha="center", color=INK, bbox=dict(fc="white", ec="none", alpha=.75, pad=.8))
ax[0].legend(handles=[plt.Rectangle((0, 0), 1, 1, fc=c) for *_, c in L], labels=[n for n, *_ in L], loc="lower left", bbox_to_anchor=(0, .12), frameon=False, fontsize=8, handlelength=1.2)
fig.subplots_adjust(hspace=.04)
fig.savefig("paper/figs/Figure_2.pdf", dpi=400)

# counties under three options
K = pd.read_csv("md_program/revision_counties.csv")
o = K.drop_duplicates("county").sort_values("residents").tail(24).county.tolist()
P_ = K.pivot(index="county", columns="way", values="eligible").loc[o]
n_ = K.drop_duplicates("county").set_index("county").residents.loc[o]
fig, a = plt.subplots(figsize=(7.1, 5.6))
y = np.arange(len(o))
a.hlines(y, P_.min(axis=1), P_.max(axis=1), color="#dddbd3", lw=1.2, zorder=1)
for c, col, mk, lab in (("map", INK, "|", "2021 map, and the ranking with county shares kept"), ("ranks within counties", BLUE, "o", "ranks within counties, shares free"), ("ranks over the State", ORANGE, "D", "ranks over the State, shares free")):
    a.scatter(P_[c], y, s=95 if mk == "|" else 26, marker=mk, color=col, lw=2 if mk == "|" else .6, ec=None if mk == "|" else "white", label=lab, zorder=3)
a.set_yticks(y, [f"{i.replace(' County', '').replace('Baltimore city', 'Baltimore City') if i != 'Baltimore County' else i}  ({v / 1000:,.0f})" for i, v in n_.items()], fontsize=7.5)
a.set(xlim=(-2, 102), xlabel="Eligible residents, % (urban residents of the county in brackets, thousands)")
a.grid(axis="x", color="#eceae5", lw=.6)
a.set_axisbelow(True)
a.legend(loc="upper center", bbox_to_anchor=(.45, 1.09), ncols=3, frameon=False, fontsize=7.5, handletextpad=.3, columnspacing=1.2)
fig.savefig("paper/figs/Figure_3.pdf")

# gain against the residents who change place
t = pd.read_csv("md_program/revision_turnover.csv")
t = t[t.name.str.count(r" \| ").eq(2) & ~t.name.str.contains("minus map")]
t[["how", "limit", "what"]] = t.name.str.split(" | ", expand=True, regex=False)
t = t.pivot(index=["how", "limit"], columns="what", values="estimate").reset_index().sort_values("residents who lose, %")
fig, ax = plt.subplots(1, 2, figsize=(7.1, 3.1))
zero = {"reach, low-income in hot places": 70.52, "x": 0}
for a, col, t0 in ((ax[0], "reach, low-income in hot places", "Low-income residents of hot places"), (ax[1], None, "Low-income residents who change place")):
    for how, c, ls, lab in (("best possible", MUTED, (0, (4, 2)), "best possible\n(knows the outcome)"), ("swap by rank", BLUE, "-", "swaps by rank")):
        z = t[(t.how == how) & (t["residents who lose, %"] < 14.1)]
        x = np.r_[0, z["residents who lose, %"]]
        if col:
            a.plot(x, np.r_[70.52, z[col]], color=c, ls=ls, lw=2, marker="o" if how != "best possible" else None, ms=4.5, mec="white", mew=.6)
        elif how == "swap by rank":
            for q_, cc, l2 in (("low-income residents who gain, thousand", BLUE, "gain"), ("low-income residents who lose, thousand", ORANGE, "lose")):
                a.plot(x, np.r_[0, z[q_]], color=cc, lw=2, marker="o", ms=4.5, mec="white", mew=.6)
                a.annotate(l2, (x[-1], z[q_].iloc[-1]), xytext=(5, -3), textcoords="offset points", fontsize=8)
    a.set(xlim=(0, 15.6), xlabel="Residents who lose eligibility, % of all\n(as many gain it)")
    a.set_title(t0, fontsize=8.5)
    a.grid(color="#eceae5", lw=.6)
    a.set_axisbelow(True)
ax[0].set(ylabel="Eligible, %", ylim=(68, 100))
ax[1].set(ylabel="Thousand residents", ylim=(0, 190))
ax[0].text(.4, 95.2, "best possible\n(uses the outcome)", fontsize=7.5, ha="left", color=INK)
ax[0].text(9.2, 83.2, "swaps of the\nworst- for the\nbest-ranked tracts", fontsize=7.5, color=INK, va="top")
fig.subplots_adjust(wspace=.28)
fig.savefig("paper/figs/Figure_4.pdf")

# supplement: each urban area
b = pd.read_csv("tree_law/newareas_by_area.csv")
c1, c2 = "low-income, hottest quarter | minus Maryland's tests", "all low-income | minus Maryland's tests"
z = b[b.set == "51 areas used before"].sort_values(c1).reset_index(drop=True)
fig, a = plt.subplots(figsize=(6.6, 8))
a.axvline(0, color="#8a8983", lw=.8)
a.hlines(z.index, z[c1], z[c2], color="#dddbd3", lw=1)
a.scatter(z[c1], z.index, s=24, color=BLUE, ec="white", lw=.6, zorder=3, label="low-income residents of the hottest quarter")
a.scatter(z[c2], z.index, s=22, marker="D", color=ORANGE, ec="white", lw=.6, zorder=3, label="all low-income residents")
a.set_yticks(z.index, z.ua.str.replace("--", "–"), fontsize=6.5)
a.set(xlabel="Lead of the income and canopy ranking over Maryland's tests, points", ylim=(-1, len(z)))
a.grid(axis="x", color="#eceae5", lw=.6)
a.set_axisbelow(True)
a.legend(loc="lower right", frameon=False, fontsize=7.5)
fig.savefig("paper/figs/forest.pdf")
z = b[b.set == "new areas"]
fig, ax = plt.subplots(1, 2, figsize=(7.1, 2.6), sharey=True)
for a, c, t0 in ((ax[0], c1, "Low-income, hottest quarter"), (ax[1], c2, "All low-income")):
    v = z[c].clip(-30, 50)
    a.hist(v, bins=np.arange(-30, 52, 2.5), color=BLUE, ec="white", lw=.6)
    a.axvline(0, color=INK, lw=.8)
    a.axvline(z[c].median(), color=ORANGE, lw=1.4)
    a.set(xlabel="Lead over Maryland's tests, points")
    a.set_title(t0, fontsize=8.5)
ax[0].set_ylabel("Urban areas")
fig.savefig("paper/figs/newareas.pdf")

# supplement: all the choices
o = pd.read_csv("md_program/revision_speccurve.csv")
fig, a = plt.subplots(figsize=(7.1, 2.8))
for n, c, lab in (("county shares kept", BLUE, "county shares kept"), ("ranks over the State", ORANGE, "ranks over the State"), ("ranks within counties", "#8a8983", "ranks within counties, shares free")):
    v = np.sort(o[o.counties == n].lead)
    a.plot(np.arange(len(v)), v, color=c, lw=2, label=lab)
a.axhline(0, color=INK, lw=.8)
a.set(xlabel="360 combinations of choices for each version, in order of result", ylabel="Lead over the 2021 map, points")
a.grid(axis="y", color="#eceae5", lw=.6)
a.legend(frameon=False, fontsize=7.5, loc="upper left")
fig.savefig("paper/figs/speccurve.pdf")
