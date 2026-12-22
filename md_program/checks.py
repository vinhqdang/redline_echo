"""The official maps against other ways to choose as many residents, and checks added after the first results. Writes checks.csv.

Main comparison: whole tracts, as in the law, ranked within counties on canopy and on the tract median incomes of 2015-2019 that the State
itself used. Need is measured with the share of residents below 200% of the poverty line, a different variable from a later survey.
"""
import geopandas as gpd
import numpy as np
import pandas as pd

from analyse import load, rank

OUT = []


def put(name, e, lo=np.nan, hi=np.nan, n=np.nan):
    OUT.append((name, e, lo, hi, n))
    print(f"{name:104} {e:9.2f} [{lo:.2f}, {hi:.2f}] {n}")


d = load()
t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid")
raw = gpd.read_file("zip://data/tree_law/tes26/md.zip", ignore_geometry=True).set_index("GEOID")
d["health"] = raw.health_nor.replace(-9999, np.nan).reindex(d.geoid).to_numpy()
d["acres"] = pd.read_csv("md_program/space.csv", dtype={"geoid": str}).set_index("geoid").acres.reindex(d.geoid).fillna(0).to_numpy()
P, li, poc = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy(), d.poc.fillna(0).to_numpy()
E, city = d.e_any.to_numpy(), d.county.str.contains("Baltimore city", case=False).to_numpy()
u, un = pd.factorize(d.tract10)
C = np.array([np.bincount(g, minlength=len(un)) for g in np.random.default_rng(2).integers(0, len(un), (2000, len(un)))])
agg = lambda x: np.bincount(u, np.asarray(x, float), len(un))
f = lambda m, x: 100 * (C @ agg(m * x)) / (C @ agg(x))
pc = lambda z: np.nanpercentile(z, [2.5, 97.5])
size = P @ E / P.sum()

# tract values, in tracts as in the law
w = lambda c: (d[c] * P).groupby(u).sum() / pd.Series(P).where(d[c].notna()).groupby(u).sum()
T = pd.DataFrame({"county": d.groupby(u).county.first(), "pop": agg(P), "canopy": w("canopy"), "tes": w("tes"), "poor": -w("lowinc")})
T["income"] = t.income.reindex(un).to_numpy()
put("tracts without a median income", T.income.isna().sum(), n=len(T))
T["all"] = 1


def ranks(D, cols, by):
    return {c: rank(D, c, by=by).reindex(D.index).to_numpy() for c in cols}


def cut(score, p, s=None):
    """The places with the lowest score that together hold at most the given share of residents; ties in random order."""
    o = np.lexsort((np.random.default_rng(3).random(len(p)), score))
    m = np.zeros(len(p))
    m[o[np.cumsum(p[o]) <= (s or size) * p.sum()]] = 1
    return m


def tract_ways(by, s=None, wt=1.):
    r = ranks(T, ("canopy", "tes", "income", "poor"), by)
    r["income"] = np.where(np.isnan(r["income"]), r["poor"], r["income"])
    q = T["pop"].to_numpy()
    return {"Tree Equity Score": cut(r["tes"], q, s)[u], "low canopy": cut(r["canopy"], q, s)[u], "low income": cut(r["income"], q, s)[u], "equal weight": cut(wt * r["income"] + r["canopy"], q, s)[u]}


d["poor"], d["all"] = -d.lowinc.fillna(0), 1
rb = ranks(d, ("canopy", "tes", "poor", "heat"), "county")
hot, low = rb["heat"] >= .75, rb["canopy"] <= .25
sick = (rank(d.assign(m=-d.health), "m", by="all").reindex(d.index) <= .25).to_numpy()
goals = {"low-income in hottest quarter": P * li * hot, "all low-income": P * li, "all in hottest quarter": P * hot, "residents of color in hottest quarter": P * poc * hot,
         "all residents of color": P * poc, "worst health quarter in hottest quarter": P * sick * hot}


def compare(label, ways, base, goals=goals):
    for k, m in ways.items():
        put(f"{label} | {k} | size", 100 * m @ P / P.sum())
        for n, x in goals.items():
            put(f"{label} | {k} | {n}", 100 * m @ x / x.sum(), *pc(f(m, x)))
    top = list(ways)[-1]
    for a, b in [(top, k) for k in list(ways)[:-1]] + [(k, base) for k in list(ways)[1:-1] if base in ways]:
        for n, x in goals.items():
            put(f"{label} | {a} minus {b} | {n}", 100 * (ways[a] - ways[b]) @ x / x.sum(), *pc(f(ways[a], x) - f(ways[b], x)))


maps = {"map 2021": E, "map 2024": d.e2024.to_numpy(), "map 2026": d.e2026.to_numpy()}
compare("maps", maps, "map 2021")
compare("tracts", {"map 2021": E} | tract_ways("county"), "map 2021")
compare("tracts, State ranks", {"map 2021": E} | tract_ways("all"), "map 2021")
compare("tracts, size of 2026 map", {"map 2026": maps["map 2026"]} | tract_ways("county", P @ maps["map 2026"] / P.sum()), "map 2026")
compare("block groups", {"map 2021": E, "Tree Equity Score": cut(rb["tes"], P), "low canopy": cut(rb["canopy"], P), "low income": cut(rb["poor"], P), "equal weight": cut(rb["poor"] + rb["canopy"], P)}, "map 2021")
main = tract_ways("county")
two = dict(list(goals.items())[:3])
for wt in (.5, 2):
    m = tract_ways("county", wt=wt)["equal weight"]
    for n, x in two.items():
        put(f"weight of income {wt} | {n} | minus map 2021", 100 * (m - E) @ x / x.sum(), *pc(f(m, x) - f(E, x)))
        put(f"weight of income {wt} | {n} | minus Tree Equity Score", 100 * (m - main["Tree Equity Score"]) @ x / x.sum(), *pc(f(m, x) - f(main["Tree Equity Score"], x)))
for h in (.5, .9):
    x = P * li * (rb["heat"] >= h)
    for b, m in (("map 2021", E), ("Tree Equity Score", main["Tree Equity Score"])):
        put(f"hottest {100 - 100 * h:.0f}%, low-income | equal weight minus {b}", 100 * (main["equal weight"] - m) @ x / x.sum(), *pc(f(main["equal weight"], x) - f(m, x)))
for s in (.2, .3, .4):
    v = tract_ways("county", s)
    for n, x in two.items():
        put(f"size {s} | {n} | equal weight minus Tree Equity Score", 100 * (v["equal weight"] - v["Tree Equity Score"]) @ x / x.sum(), *pc(f(v["equal weight"], x) - f(v["Tree Equity Score"], x)))

# hot places and ranks, each within counties, urban areas or the whole State
T["ua"] = d.groupby(u).ua.agg(lambda x: x.mode()[0])
units = {"county": "county", "urban area": "ua", "State": "all"}
for tl, tu_ in units.items():
    hq = (rank(d, "heat", by=tu_).reindex(d.index) >= .75).to_numpy()
    put(f"units | hot within {tl} | share of the group in Baltimore City", 100 * (P * li * hq)[city].sum() / (P * li * hq).sum())
    for n, x in (("low-income in hottest quarter", P * li * hq), ("all in hottest quarter", P * hq)):
        put(f"units | hot within {tl} | map 2021 | {n}", 100 * E @ x / x.sum(), *pc(f(E, x)))
        for rl, ru in units.items():
            v = tract_ways(ru)
            for k in ("Tree Equity Score", "low canopy", "low income", "equal weight"):
                put(f"units | hot within {tl} | {k}, ranks within {rl} | {n}", 100 * v[k] @ x / x.sum(), *pc(f(v[k], x)))
            for b, m in (("map 2021", E), ("Tree Equity Score", v["Tree Equity Score"])):
                put(f"units | hot within {tl} | equal weight, ranks within {rl}, minus {b} | {n}", 100 * (v["equal weight"] - m) @ x / x.sum(), *pc(f(v["equal weight"], x) - f(m, x)))
v = tract_ways("ua")
for b, m in (("map 2021", E), ("Tree Equity Score", v["Tree Equity Score"])):
    x = P * li
    put(f"units | equal weight, ranks within urban area, minus {b} | all low-income", 100 * (v["equal weight"] - m) @ x / x.sum(), *pc(f(v["equal weight"], x) - f(m, x)))
for b, m in (("map 2021", E), ("Tree Equity Score", main["Tree Equity Score"])):
    x = P * sick
    put(f"all residents, worst health quarter | equal weight minus {b}", 100 * (main["equal weight"] - m) @ x / x.sum(), *pc(f(main["equal weight"], x) - f(m, x)))

# variants of the law
O = (d.e_other + d.e_both).to_numpy()
hud = np.maximum(E, d.hud)
# the map with a threshold on canopy in place of, or beside, the state average on unemployment
least = (ranks(T, ("canopy",), "county")["canopy"] <= .25)[u]
ti, tu = (t[c].reindex(d.tract10).to_numpy() for c in ("income", "unemp"))
red = (d.e_only + d.e_both).to_numpy()
state = np.nanmin(t.unemp[t.qualifying.eq("High Unemployment")])
poorer = ti <= t.income[t.qualifying.fillna("").str.contains("Low Income")].max()
put("lowest unemployment that qualifies", state)
extra = {f"income, redlining, unemployment over {k} times the lowest that qualifies, or least canopy quarter": np.maximum(red, (poorer | (tu >= k * state) | (least > 0)).astype(float)) for k in (1.5, 2)}
extra["income, redlining or least canopy quarter"] = np.maximum(red, (poorer | (least > 0)).astype(float))
for k, m in {**extra, "map without redlining": O, "map with public housing": hud, "map or least canopy quarter of tracts": np.maximum(E, (ranks(T, ("canopy",), "county")["canopy"] <= .25)[u]),
             "map and canopy below the county middle": E * (ranks(T, ("canopy",), "county")["canopy"] <= .5)[u]}.items():
    put(f"variant | {k} | size", 100 * m @ P / P.sum())
    for n, x in two.items():
        put(f"variant | {k} | {n}", 100 * m @ x / x.sum())
        put(f"variant | {k} minus map 2021 | {n}", 100 * (m - E) @ x / x.sum(), *pc(f(m, x) - f(E, x)))

# who gains and who loses
m = main["equal weight"]
put("changes | residents who lose eligibility, thousand", P @ (E * (1 - m)) / 1e3)
put("changes | residents who gain, thousand", P @ ((1 - E) * m) / 1e3)
for l, z in (("lose", E * (1 - m)), ("gain", (1 - E) * m), ("keep", E * m)):
    put(f"changes | {l}: low-income share", 100 * (P * z) @ li / (P @ z))
    put(f"changes | {l}: residents of color", 100 * (P * z) @ poc / (P @ z))
    put(f"changes | {l}: canopy", 100 * (P * z) @ d.canopy / (P @ z))
    put(f"changes | {l}: heat difference", (P * z) @ d.heat / (P @ z))
for c in ("Baltimore city", "Baltimore County", "Prince George", "Montgomery", "Anne Arundel"):
    k = d.county.str.contains(c, case=False).to_numpy() * P
    for n, x in (("residents", k), ("low-income residents", k * li), ("residents of color", k * poc)):
        put(f"by county | {c} | {n}: map 2021", 100 * E @ x / x.sum())
        put(f"by county | {c} | {n}: equal weight", 100 * m @ x / x.sum())
state = tract_ways("all")["equal weight"]
for c, k in d.groupby("county").groups.items():
    q = P[k]
    put(f"every county | {c} | residents, thousand; map 2021; equal weight", q.sum() / 1e3, 100 * q @ E[k] / q.sum(), 100 * q @ m[k] / q.sum(), d.tract10[k].nunique())
    put(f"every county | {c} | equal weight, State ranks", 100 * q @ state[k] / q.sum())
for n, x in (("residents", P * city), ("low-income residents", P * city * li), ("residents of color", P * city * poc)):
    put(f"by county | Baltimore city | {n}: equal weight, State ranks", 100 * state @ x / x.sum())
put("program trees in tracts of the equal-weight ranking, percent", 100 * d.trees @ m / d.trees.sum())

# how areas qualify
inc = t.income.reindex(d.tract10).to_numpy()
G = {"redlining only": (d.e_only, ["only"], True), "redlining and another test": (d.e_both, ["both"], True), "other tests, Baltimore City": (d.e_other * city, ["other"], city), "other tests, elsewhere": (d.e_other * ~city, ["other"], ~city),
     "unemployment only": (d.e_other * (d.qualifying == "High Unemployment"), None, None), "all eligible": (d.e_any, ["only", "both", "other"], True), "all urban residents": (d["all"], None, None)}
for l, (z, parts, where) in G.items():
    z = np.asarray(z, float)
    q = P * z
    put(f"groups | {l} | residents, thousand", q.sum() / 1e3, n=int(d.tract10[z > .01].nunique()))
    put(f"groups | {l} | percent of eligible residents", 100 * q.sum() / (P @ E))
    k = ~np.isnan(inc)
    put(f"groups | {l} | average tract median income", inc[k] @ q[k] / q[k].sum())
    for n, x in (("low-income", li), ("residents of color", poc), ("canopy", d.canopy)):
        put(f"groups | {l} | {n}", 100 * q @ x / q.sum())
    put(f"groups | {l} | heat difference", q @ d.heat / q.sum())
    if parts:
        for v, lab in (("trees", "program trees"), ("sites", "program sites"), ("atrees", "trees of all programs")):
            put(f"groups | {l} | {lab}", sum((d[f"{v}_{p}"] * where).sum() for p in parts))
        put(f"groups | {l} | program trees per 1,000", 1000 * sum((d[f"trees_{p}"] * where).sum() for p in parts) / q.sum())
put("groups | redlining only | in Baltimore City, percent", 100 * (P * d.e_only)[city].sum() / (P @ d.e_only))
put("groups | redlining only | still on the 2026 map, percent", 100 * (P * np.minimum(d.e_only, d.e2026)).sum() / (P @ d.e_only))
put("Baltimore City: residents on the 2021 map", 100 * (P * E)[city].sum() / P[city].sum())


def ratio(name, w, flag, base):
    """share of w in the flagged places over the share of base there"""
    w, flag, base = (np.asarray(x, float) for x in (w, flag, base))
    s = [agg(x) for x in (w * flag, w, base * flag, base)]
    e, b = [x.sum() for x in s], [C @ x for x in s]
    put(name, (e[0] / e[1]) / (e[2] / e[3]), *pc((b[0] / b[1]) / (b[2] / b[3])))
    return (b[0] / b[1]) / (b[2] / b[3])


on = {v: d[[f"{v}_{k}" for k in ("only", "both", "other")]].sum(axis=1).to_numpy() for v in ("trees", "sites", "vtrees", "vsites")}
top = on["trees"] < np.sort(on["trees"])[-10]
put("trees in the ten block groups with most, percent", 100 * on["trees"][~top].sum() / on["trees"].sum())
put("trees in polygon records, percent", 100 * d.ptrees.sum() / on["trees"].sum())
ba, wa = (d.ua.str.startswith(x).to_numpy() for x in ("Baltimore", "Washington"))
for fl, l in ((low, "least canopy quarter"), (hot, "hottest quarter")):
    for v in ("trees", "sites"):
        a = ratio(f"ratio | {l} | program {v}, eligible land", on[v], fl, P * E)
        b = ratio(f"ratio | {l} | voucher {v}, eligible land", on["v" + v], fl, P * E)
        put(f"ratio | {l} | program minus voucher, {v}, eligible land", OUT[-2][1] - OUT[-1][1], *pc(a - b))
        a = ratio(f"ratio | {l} | program {v}, all urban land", d[v], fl, P)
        b = ratio(f"ratio | {l} | voucher {v}, all urban land", d["v" + v], fl, P)
        put(f"ratio | {l} | program minus voucher, {v}, all urban land", OUT[-2][1] - OUT[-1][1], *pc(a - b))
    x = on["trees"]
    for n, k in {"Baltimore urban area": ba, "Washington urban area": wa, "without ten largest block groups": top, "without Prince George's": ~d.county.str.contains("Prince George"), "without Montgomery": ~d.county.str.contains("Montgomery"), "without Baltimore City": ~city}.items():
        ratio(f"ratio | {l} | program trees, {n}", x * k, fl, P * E * k)
    ratio(f"ratio | {l} | program trees, without polygon records", x - d.ptrees, fl, P * E)

b = np.minimum(E, d.e2026) > .5
put("space | rank correlation of listed acres and trees per resident, land on both maps", pd.Series(d.acres / P)[b].corr(pd.Series(on["trees"] / P)[b], method="spearman"), n=int(b.sum()))
for l, k in (("cooler half", rb["heat"] < .5), ("hottest quarter", hot)):
    put(f"space | {l}: listed acres per 1,000 residents", 1000 * d.acres[b & k].sum() / P[b & k].sum())
put("rank correlation of canopy and heat", pd.Series(rb["canopy"]).corr(pd.Series(rb["heat"]), method="spearman"))
pd.DataFrame(OUT, columns="name estimate lo hi n".split()).to_csv("md_program/checks.csv", index=False, float_format="%.4f")
