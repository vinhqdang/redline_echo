"""Analyses added for the revision; follows PLAN_revision.md, parts B-G, and two additions marked below. Usage: python md_program/revision.py [part ...]. Writes revision_<part>.csv."""
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.optimize import linprog

from analyse import load, rank

d = load()
d["all"] = 1
x = d.geoid.map(pd.read_csv("md_program/blocks.csv", dtype={"geoid": str}).set_index("geoid").p_any)
P, li, E, EB = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy(), d.e_any.to_numpy(), x.fillna(d.e_any).to_numpy()
raw = gpd.read_file("zip://data/tree_law/tes26/md.zip", ignore_geometry=True).set_index("GEOID")
land = raw.land_area.reindex(d.geoid).to_numpy(float)
b4 = pd.read_csv("md_program/before2021.csv", dtype={"geoid": str}).set_index("geoid").reindex(d.geoid).reset_index(drop=True)
d["lst"], d["tcc"] = b4.lst.to_numpy(), b4.tcc2019.to_numpy()
u, un = pd.factorize(d.tract10)
nt = len(un)
agg = lambda v: np.bincount(u, np.asarray(v, float), nt)


def acs(t, c):
    v = pd.read_csv(f"data/md_program/acs19_{t}.dat", sep="|", dtype=str, usecols=["GEO_ID"] + c)
    v = v[v.GEO_ID.str.startswith("1400000US24")]
    return v.set_index(v.GEO_ID.str[9:])[c].apply(pd.to_numeric, errors="coerce")


pov = acs("c17002", ["C17002_E001", "C17002_E008"])
li19 = (1 - pov.C17002_E008 / pov.C17002_E001.where(pov.C17002_E001 > 0)).reindex(d.tract10).fillna(0).to_numpy()
d["li19"] = li19
inc = acs("b19013", ["B19013_E001", "B19013_M001"]).reindex(un)
lab = acs("b23025", ["B23025_E003", "B23025_M003", "B23025_E005", "B23025_M005"]).reindex(un)
w = lambda c: ((d[c] * P).groupby(u).sum() / pd.Series(P).where(d[c].notna()).groupby(u).sum()).to_numpy()
T = pd.DataFrame({"county": d.groupby(u).county.first(), "pop": agg(P), "poor": -w("lowinc"), "income": inc.B19013_E001.where(inc.B19013_E001 > 0).to_numpy(),
                  "unemp": -(100 * lab.B23025_E005 / lab.B23025_E003.where(lab.B23025_E003 > 0)).to_numpy(), "canopy": w("canopy"), "tcc": w("tcc"), "heat": -w("heat"), "lst": -w("lst"), "tes": w("tes")})
T["poor19"] = -w("li19")
q, tie, cty = T["pop"].to_numpy(), np.random.default_rng(3).random(nt), pd.factorize(T.county)[0]
R = {c: rank(T, c).reindex(T.index).to_numpy() for c in T.columns.drop(["county", "pop"])}
# tracts without a 2015-2019 median income: the main analysis uses 2020-2024 low income (poor); before() uses 2015-2019 low income (poor19)
miss = np.isnan(R["income"])
inc19 = np.where(miss, R["poor19"], R["income"])
R["income"] = np.where(miss, R["poor"], R["income"])
R["unemp"] = np.where(np.isnan(R["unemp"]), 1, R["unemp"])


def keep(z, quota=None, size=None):
    """Tracts in order of z within each county up to its quota (residents on the map unless given); the last tract counts in part."""
    size = q if size is None else size
    quota = np.bincount(cty, agg(P * E)) if quota is None else quota
    o = np.lexsort((tie, z, cty))
    s, c = size[o], cty[o]
    cum = np.cumsum(s) - s
    first = np.r_[True, c[1:] != c[:-1]]
    cum -= np.maximum.accumulate(np.where(first, cum, 0))
    out = np.zeros(nt)
    out[o] = np.clip((quota[c] - cum) / np.maximum(s, 1e-9), 0, 1)
    return out


hot = lambda c, by: (rank(d, c, by=by).reindex(d.index) >= .75).to_numpy()
G = {"low-income, hot in county": P * li * hot("heat", "county"), "low-income, hot in urban area": P * li * hot("heat", "ua"), "low-income, hot in State": P * li * hot("heat", "all"), "all low-income": P * li, "all, hot in county": P * hot("heat", "county")}
z19 = pd.read_csv("data/gaz_tracts.txt", sep="\t", dtype={"GEOID": str}, encoding="latin-1")
z19.columns = z19.columns.str.strip()
z19 = z19.set_index("GEOID").reindex(un)
g = gpd.GeoSeries(gpd.points_from_xy(z19.INTPTLONG, z19.INTPTLAT), crs=4269).to_crs(26985)
X, Y = g.x.to_numpy(), g.y.to_numpy()
blk = pd.factorize(pd.Series(list(zip(X // 10000, Y // 10000))))[0]


def weights(b, n=2000, seed=2):
    k = b.max() + 1
    return np.array([np.bincount(i, minlength=k)[b] for i in np.random.default_rng(seed).integers(0, k, (n, k))])


CT, CB = weights(np.arange(nt)), weights(blk)
OUT = []


def put(*r):
    OUT.append(r)
    print(f"{r[0]:92} {r[1]:9.2f} [{r[2]:.2f}, {r[3]:.2f}] blocks [{r[4]:.2f}, {r[5]:.2f}]" if len(r) == 6 else f"{r[0]:92} {r[1]:9.2f}")


def lead(name, a, b, v):
    """Difference in reach between eligibility a and b (by block group) for the residents v, with draws of tracts and of 10 km blocks."""
    y = [np.percentile(100 * (C @ agg((a - b) * v)) / (C @ agg(v)), [2.5, 97.5]) for C in (CT, CB)]
    put(name, 100 * (a - b) @ v / v.sum(), *y[0], *y[1])


reach = lambda a, v: 100 * a @ v / v.sum()
EQ = keep(R["income"] + R["canopy"])[u]


def before():
    """Part B: nothing later than 2020."""
    h = {"hot in county": hot("lst", "county"), "hot in State, absolute": hot("lst", "all"), "hot in urban area": hot("lst", "ua")}
    k_old, k_m, k_s = keep(R["income"] + R["tcc"]), keep(inc19 + R["tcc"]), keep(inc19)
    print("tracts without a 2015-2019 income", int(miss.sum()), "of", nt, "| residents, thousand", round(q[miss].sum() / 1e3, 1), "| eligible residents changed, thousand: income and canopy", round((np.abs(k_m - k_old) * q).sum() / 1e3, 2), "income", round((np.abs(k_s - keep(R["income"])) * q).sum() / 1e3, 2))
    m, s = k_m[u], k_s[u]
    for x1, x2 in (("canopy", "tcc"), ("heat", "lst")):
        put(f"rank correlation in counties, block groups | {x1} and {x2}", rank(d, x1).reindex(d.index).corr(rank(d, x2).reindex(d.index)))
        put(f"rank correlation in counties, tracts | {x1} and {x2}", np.corrcoef(R[x1], R[x2])[0, 1])
    print("rank correlation in counties: canopy and NLCD", round(np.corrcoef(R["canopy"], R["tcc"])[0, 1], 3), "| heat and Landsat", round(np.corrcoef(R["heat"], R["lst"])[0, 1], 3))
    k = d.lst.notna()
    for ua, i in d[k].groupby("ua").groups.items():
        if len(i) > 300:
            a, b = d.loc[i, "lst"], d.loc[i, "heat"]
            print(ua, len(i), "corr", round(a.corr(b), 3), "SD ratio TES/Landsat", round(b.std() / a.std(), 2), "slope", round(np.polyfit(a, b, 1)[0], 2), "mean LST", round(a.mean(), 1))
    print("absolute, C: map and all residents; quarter threshold", round(np.average(d.lst[k], weights=P[k] * E[k] + 1e-9), 2), round(np.average(d.lst[k], weights=P[k]), 2), round(d.lst[h["hot in State, absolute"]].min(), 2))
    for n, i in h.items():
        v = P * li19 * i
        put(f"reach of the 2021 map | low-income, {n}", reach(E, v))
        put(f"reach of income and canopy | low-income, {n}", reach(m, v))
        lead(f"income and canopy minus map | low-income, {n}", m, E, v)
        lead(f"income and canopy minus income | low-income, {n}", m, s, v)
    lead("income and canopy minus map | all low-income", m, E, P * li19)
    ok = (~miss)[u]  # the same leads with the tracts lacking a 2015-2019 income left out of outcome and map comparison
    lead("income and canopy minus map | low-income, hot in county, without tracts lacking an income", m, E, P * li19 * h["hot in county"] * ok)
    lead("income and canopy minus map | all low-income, without tracts lacking an income", m, E, P * li19 * ok)
    lead("income and canopy minus map | all, hot in county", m, E, P * h["hot in county"])
    lead("paper's version (2026 canopy) minus map | low-income 2019, hot 2018-2020 in county", EQ, E, P * li19 * h["hot in county"])
    lead("paper's version (2026 canopy) minus map | low-income as in paper, hot in State, absolute", EQ, E, P * li * h["hot in State, absolute"])
    red = d.e_only.to_numpy() * P
    for n, v in (("redlining only", red), ("redlining and another", P * d.e_both), ("other tests, Baltimore City", P * d.e_other * d.county.str.contains("Baltimore city", case=False)), ("other tests, elsewhere", P * d.e_other * ~d.county.str.contains("Baltimore city", case=False)), ("all residents", P)):
        put(f"mean surface temperature 2018-2020, C | {n}", np.average(d.lst[k], weights=v[k]))


def parts():
    """Part C: what each part of the rule adds, every county keeping its share."""
    r = R
    S = {"map of 2021": E, "income or unemployment": keep(np.minimum(r["income"], r["unemp"]) + 1e-6 * (r["income"] + r["unemp"]))[u], "unemployment": keep(r["unemp"])[u], "income and unemployment, mean": keep(r["income"] + r["unemp"])[u], "income": keep(r["income"])[u],
         "canopy": keep(r["canopy"])[u], "heat 2018-2020": keep(r["lst"])[u], "heat 2024-2026": keep(r["heat"])[u], "income or canopy": keep(np.minimum(r["income"], r["canopy"]) + 1e-6 * (r["income"] + r["canopy"]))[u],
         "income and canopy, mean": EQ, "income and heat 2018-2020, mean": keep(r["income"] + r["lst"])[u], "income and heat 2024-2026, mean": keep(r["income"] + r["heat"])[u], "income, canopy and unemployment, mean": keep(r["income"] + r["canopy"] + r["unemp"])[u]}
    V = {"low-income, hot 2024-2026": P * li * hot("heat", "county"), "low-income, hot 2018-2020": P * li * hot("lst", "county"), "all low-income": P * li}
    for n, m in S.items():
        for k, v in V.items():
            put(f"reach | {n} | {k}", reach(m, v))
    for a, b in (("income or unemployment", "map of 2021"), ("income", "income or unemployment"), ("income and canopy, mean", "income"), ("income and canopy, mean", "canopy"), ("income and canopy, mean", "income or canopy"), ("income and canopy, mean", "income and heat 2018-2020, mean"), ("income and canopy, mean", "income and heat 2024-2026, mean"),
                 ("income", "map of 2021"), ("canopy", "map of 2021"), ("income and heat 2018-2020, mean", "map of 2021"), ("income or canopy", "map of 2021"), ("income and canopy, mean", "map of 2021"), ("income, canopy and unemployment, mean", "income and canopy, mean")):
        for k, v in V.items():
            lead(f"lead | {a} minus {b} | {k}", S[a], S[b], v)


def choice():
    """Part D: draws in which the choice of tracts is made anew."""
    rng, n = np.random.default_rng(7), 2000
    i0, se = T.income.to_numpy(), (inc.B19013_M001 / 1.645).where(inc.B19013_M001 > 0).to_numpy()
    print("tracts with an income but no margin of error", int((np.isfinite(i0) & ~np.isfinite(se)).sum()), "| median coefficient of variation", round(np.nanmedian(se / i0), 3))
    se = np.where(np.isfinite(se), se, np.nanmedian(se / i0) * i0)

    def ranks(v, wt):
        o = np.lexsort((tie, v, cty))
        s, c = wt[o], cty[o]
        cum = np.cumsum(s) - s / 2
        first = np.r_[True, c[1:] != c[:-1]]
        cum -= np.maximum.accumulate(np.where(first, np.cumsum(s) - s, 0))
        out = np.zeros(nt)
        out[o] = cum / np.maximum(np.bincount(c, s, cty.max() + 1)[c], 1e-9)
        return out
    pe, A = agg(P * E), {k: (agg(v), agg(v * E)) for k, v in G.items()}
    res = {(a, k): [] for a in ("income error only", "income error and tracts", "income error and 10 km blocks") for k in G}
    same = np.zeros(nt)
    base = keep(R["income"] + R["canopy"])
    for j in range(n):
        v = i0 + rng.standard_normal(nt) * se
        v = np.where(np.isnan(v), np.nanmedian(i0), v)
        for a, wt in (("income error only", np.ones(nt)), ("income error and tracts", CT[j]), ("income error and 10 km blocks", CB[j])):
            m = keep(np.where(np.isnan(i0), R["poor"], ranks(v, q * wt)) + ranks(T.canopy.to_numpy(), q * wt), np.bincount(cty, pe * wt, cty.max() + 1), q * wt) * (wt > 0)
            if a == "income error only":
                same += m
            for k, (x1, x0) in A.items():
                res[a, k].append(100 * ((m * wt) @ x1 - wt @ x0) / (wt @ x1))
    for (a, k), v in res.items():
        put(f"lead over the map, {a}, tracts chosen anew | {k}", np.mean(v), *np.percentile(v, [2.5, 97.5]), np.nan, np.nan)
    f = same / n
    put("residents always or never chosen in 95% of draws of income, %", 100 * q[(f >= .95) | (f <= .05)].sum() / q.sum())
    put("of residents chosen, share chosen in 95% of draws, %", 100 * (q * base)[f >= .95].sum() / (q * base).sum())
    # the tests of the map under the same errors
    ue, L = lab.B23025_E005 / lab.B23025_E003, lab.B23025_E003
    su = (np.sqrt(np.maximum((lab.B23025_M005 / 1.645) ** 2 - ue ** 2 * (lab.B23025_M003 / 1.645) ** 2, 0)) / L).to_numpy()
    rate = 5.1  # set below from the State's own row
    st = pd.read_csv("data/md_program/acs19_b23025.dat", sep="|", dtype=str).set_index("GEO_ID").loc["0400000US24"]
    rate = 100 * float(st.B23025_E005) / float(st.B23025_E003)
    a = (100 * (ue.to_numpy()[:, None] + su[:, None] * rng.standard_normal((nt, 1000)))).round(1) > round(rate, 1)
    b = (i0[:, None] + se[:, None] * rng.standard_normal((nt, 1000))) <= .75 * 84805
    f2, fu = (a | b).mean(1), a.mean(1)
    now = (100 * ue.to_numpy()).round(1) > round(rate, 1)
    nowi = i0 <= .75 * 84805
    print("state rate", rate)
    put("income and unemployment tests: residents with the same result in 95% of draws, %", 100 * q[(f2 >= .95) | (f2 <= .05)].sum() / q.sum())
    put("tracts passing on unemployment alone: share of residents passing that test in 95% of draws, %", 100 * q[now & ~nowi & (fu >= .95)].sum() / q[now & ~nowi].sum())
    put("tracts passing on unemployment alone: mean chance of passing it, %", 100 * np.average(fu[now & ~nowi], weights=q[now & ~nowi]))
    # correlogram: correlation of the two values over all pairs of tracts in a band of distance
    D = np.hypot(X[:, None] - X, Y[:, None] - Y) / 1000
    c = {"canopy": T.canopy, "heat": -T.heat, "low income": -T.poor, "what the rule gains in low-income residents of hot places": pd.Series(agg((EQ - E) * G["low-income, hot in county"]))}
    for k, v in c.items():
        v = v.fillna(v.mean()).to_numpy()
        for lo, hi in ((0, 2), (2, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 50)):
            i, j = np.where((D > lo) & (D <= hi))
            put(f"correlation of tracts {lo}-{hi} km apart | {k}", np.corrcoef(v[i], v[j])[0, 1])


def residents():
    """Part E: census block residents in place of shares of area."""
    m = keep(R["income"] + R["canopy"], np.bincount(cty, agg(P * EB)))[u]
    put("size of the map | by area", reach(E, P))
    put("size of the map | by blocks", reach(EB, P))
    for k, v in G.items():
        put(f"reach of the map | by area | {k}", reach(E, v))
        put(f"reach of the map | by blocks | {k}", reach(EB, v))
        lead(f"income and canopy minus map | by area | {k}", EQ, E, v)
        lead(f"income and canopy minus map | by blocks | {k}", m, EB, v)
    b = pd.read_csv("md_program/blocks.csv", dtype={"geoid": str}).set_index("geoid").reindex(d.geoid).reset_index(drop=True)
    tr = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid").income.reindex(d.tract10).to_numpy()
    bc = d.county.str.contains("Baltimore city", case=False).to_numpy()
    for how, f in (("area", "e_"), ("blocks", "p_")):
        e = {k: (d["e_" + k] if f == "e_" else b["p_" + k].fillna(d["e_" + k])).to_numpy() for k in ("only", "both", "other")}
        for n, s, t in (("redlining only", e["only"], "trees_only"), ("redlining and another", e["both"], "trees_both"), ("other, Baltimore City", e["other"] * bc, "trees_other"), ("other, elsewhere", e["other"] * ~bc, "trees_other")):
            W = P * s
            put(f"{n} | {how} | residents, thousand", W.sum() / 1e3)
            for k, v in (("low-income, %", 100 * li), ("people of color, %", 100 * d.poc.fillna(0)), ("canopy, %", 100 * d.canopy), ("heat", d.heat), ("surface temperature 2018-2020, C", d.lst), ("tract median income", pd.Series(tr))):
                i = v.notna().to_numpy() if hasattr(v, "notna") else np.ones(len(d), bool)
                put(f"{n} | {how} | {k}", np.average(np.asarray(v, float)[i], weights=W[i]))
            tt = d[t][bc if "Baltimore City" in n else ~bc if "elsewhere" in n else slice(None)].sum()
            put(f"{n} | {how} | program trees per 1,000 residents", 1000 * tt / W.sum())
        for k in ("low-income, hot in county", "all low-income"):
            put(f"added by redlining | {how} | {k}", reach(e["only"], G[k]))


def turnover():
    """Part F: gain against the residents who change eligibility."""
    v, L = G["low-income, hot in county"], P * li
    a, r = agg(P * (1 - E)), agg(P * E)
    f = lambda k, e: agg(k * e)
    ga, gr = f(v, 1 - E) / np.maximum(a, 1e-9), f(v, E) / np.maximum(r, 1e-9)
    la, lr = f(L, 1 - E) / np.maximum(a, 1e-9), f(L, E) / np.maximum(r, 1e-9)
    vo = P * li * (1 - hot("heat", "county"))  # low-income residents outside hot places
    go, ro = f(vo, 1 - E) / np.maximum(a, 1e-9), f(vo, E) / np.maximum(r, 1e-9)
    n, N, base = cty.max() + 1, P.sum(), reach(E, v)
    K = np.zeros((n, 2 * nt))
    K[cty, np.arange(nt)], K[cty, nt + np.arange(nt)] = 1, -1
    z = R["income"] + R["canopy"]

    def report(name, up, dn):
        put(f"{name} | residents who lose, %", 100 * dn.sum() / N)
        put(f"{name} | reach, low-income in hot places", base + 100 * (up @ ga - dn @ gr) / v.sum())
        put(f"{name} | reach, all low-income", reach(E, L) + 100 * (up @ la - dn @ lr) / L.sum())
        put(f"{name} | low-income residents who lose, thousand", dn @ lr / 1e3)
        put(f"{name} | low-income residents who gain, thousand", up @ la / 1e3)

    def net(name, up, dn):
        put(f"{name} | net change, low-income residents outside hot places, thousand", (up @ go - dn @ ro) / 1e3)
        put(f"{name} | net change, low-income residents of hot places, thousand", (up @ ga - dn @ gr) / 1e3)

    def full(name, e):
        """The rule as a block-group eligibility e, against the map E; the same rows as report()."""
        put(f"{name} | residents who lose, %", 100 * (P * E * (1 - e)).sum() / N)
        put(f"{name} | reach, low-income in hot places", reach(e, v))
        put(f"{name} | reach, all low-income", reach(e, L))
        put(f"{name} | low-income residents who lose, thousand", (L * E * (1 - e)).sum() / 1e3)
        put(f"{name} | low-income residents who gain, thousand", (L * (1 - E) * e).sum() / 1e3)
        put(f"{name} | net change, low-income residents outside hot places, thousand", (vo * (e - E)).sum() / 1e3)
        put(f"{name} | net change, low-income residents of hot places, thousand", (v * (e - E)).sum() / 1e3)

    def kept(pre, x, full_, w, k):
        """Share of the full gain over the map that x keeps, and x's gain minus three quarters of it; paired draws as in lead()."""
        dx, df = reach(x, w) - reach(E, w), reach(full_, w) - reach(E, w)
        ps, ts = [], []
        for C in (CT, CB):
            den, m = C @ agg(w), 100 * (C @ agg(E * w)) / (C @ agg(w))
            gx, gf = 100 * (C @ agg(x * w)) / den - m, 100 * (C @ agg(full_ * w)) / den - m
            ps.append(100 * gx / gf)
            ts.append(gx - .75 * gf)
        pc = lambda y: [*np.percentile(y[0], [2.5, 97.5]), *np.percentile(y[1], [2.5, 97.5])]
        put(f"{pre} | share of the full gain kept, % | {k}", 100 * dx / df, *pc(ps))
        put(f"{pre} | gain minus three quarters of the full gain | {k}", dx - .75 * df, *pc(ts))

    def zg(tag, e1, e2):
        put(f"zero gap against full replacement | residents whose eligibility differs{tag}, %", 100 * (P * np.abs(e1 - e2)).sum() / N)
        put(f"zero gap against full replacement | difference in tract totals{tag}, %", 100 * np.abs(agg(P * e1) - agg(P * e2)).sum() / N)

    def lp(c, A, b):
        s = linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=K, b_eq=np.zeros(n), bounds=list(zip(np.zeros(2 * nt), np.r_[a, r])), method="highs")
        assert s.status == 0, s.message
        return s
    for D in (1, 2, 3, 4, 5, 7.5, 10, 12.5, 15, 20, 100):
        for tag, extra in (("best possible", False), ("best possible, no net loss of low-income residents", True)):
            A, b = [np.r_[np.zeros(nt), np.ones(nt)]], [D / 100 * N]
            if extra:
                A, b = A + [np.r_[-la, lr]], b + [0]
            gain = np.r_[ga, -gr]  # reach gain in low-income residents of hot places, as a function of (up, dn)
            # (i) the highest reach
            V = -lp(-gain, A, b).fun
            # (ii) the fewest residents who lose, for that reach
            A2, b2 = A + [-gain], b + [-V * (1 - 1e-7)]
            L2 = lp(np.r_[np.zeros(nt), np.ones(nt)], A2, b2)
            # (iii) the highest reach among all low-income residents, for that reach and that loss
            A3, b3 = A2 + [np.r_[np.zeros(nt), np.ones(nt)]], b2 + [L2.fun * (1 + 1e-7)]
            s = lp(-np.r_[la, -lr], A3, b3)
            assert gain @ s.x >= V * (1 - 1e-6) - 1e-9
            report(f"{tag} | limit {D}%", s.x[:nt], s.x[nt:])
            put(f"{tag} | limit {D}% | fewest residents who lose for the highest reach, %", 100 * L2.fun / N)
            if not extra:
                net(f"{tag} | limit {D}%", s.x[:nt], s.x[nt:])

    def swap(z, gap, can_lose):
        up, dn = np.zeros(nt), np.zeros(nt)
        for c in range(n):
            i = np.flatnonzero(cty == c)
            I, J = i[np.lexsort((tie[i], z[i]))], i[np.lexsort((-tie[i], -z[i]))]
            I, J = I[a[I] > 1e-6], J[(r[J] > 1e-6) & can_lose[J]]
            x, y, A, B = 0, 0, a.copy(), r.copy()
            while x < len(I) and y < len(J) and z[J[y]] - z[I[x]] > gap:
                k = min(A[I[x]], B[J[y]])
                up[I[x]] += k
                dn[J[y]] += k
                A[I[x]] -= k
                B[J[y]] -= k
                x += A[I[x]] <= 1e-6
                y += B[J[y]] <= 1e-6
        return up, dn

    def expand(up, dn):
        """Eligibility by block group after the exchange: tracts give up eligible residents (dn) and take in ineligible ones (up)."""
        return np.where(r[u] > 0, 1 - dn[u] / np.maximum(r[u], 1e-9), 1) * E + (up[u] / np.maximum(a[u], 1e-9)) * (1 - E)
    poor = T.income.to_numpy() <= .75 * 84805
    S = {}
    for tag, ok in (("swap by rank", np.ones(nt, bool)), ("swap by rank, tracts under the income line stay", ~poor)):
        for gap in (0, .1, .2, .3, .4, .5, .6, .8, 1.):
            S[tag, gap] = swap(z, gap, ok)
            report(f"{tag} | gap in mean rank above {gap / 2:.2f}", *S[tag, gap])
            if tag == "swap by rank":
                net(f"{tag} | gap {gap / 2:.2f}", *S[tag, gap])
    EX = {k: expand(*x) for k, x in S.items()}
    for (tag, gap), e in EX.items():
        if gap in (0, .1, .2, .4, .8):
            for k, vv in G.items():
                lead(f"{tag} | gap {gap / 2:.2f} | minus map | {k}", e, E, vv)
        if gap:
            for k, vv in G.items():
                lead(f"{tag} | gap {gap / 2:.2f} | minus full exchange | {k}", e, EX[tag, 0], vv)
        if tag == "swap by rank":
            for k, vv in G.items():
                lead(f"{tag} | gap {gap / 2:.2f} | minus full replacement | {k}", e, EQ, vv)
            if gap == .4:
                lead(f"{tag} | gap {gap / 2:.2f} | minus map | low-income, not hot in county", e, E, vo)
    full("full replacement", EQ)
    for k, vv in G.items():
        lead(f"full replacement | minus map | {k}", EQ, E, vv)
    lead("full replacement | minus map | low-income, not hot in county", EQ, E, vo)
    for gap in (.1, .2, .4):
        kept(f"swap by rank | gap {gap / 2:.2f}", EX["swap by rank", gap], EQ, G["low-income, hot in county"], "low-income, hot in county")
    # zero gap against full replacement, Maryland: the same exchange with ties broken by a tiny position term
    z0, top, zb = EX["swap by rank", 0], keep(z), z + 1e-9 * (np.argsort(np.argsort(tie)) / (nt - 1))
    e_tb = expand(*swap(zb, 0, np.ones(nt, bool)))
    mg = ((top > 0) & (top < 1))[u]
    zg("", z0, EQ)
    zg(", tie-broken", e_tb, keep(zb)[u])
    put("zero gap against full replacement | residents differing in marginal tracts, %", 100 * (P * np.abs(z0 - EQ))[mg].sum() / N)
    put("zero gap against full replacement | residents differing in all other tracts, %", 100 * (P * np.abs(z0 - EQ))[~mg].sum() / N)
    # the same exchange by rank on the data before 2021: income 2015-2019 and canopy 2019 (NLCD); eligibility starts from the 2021 map
    zh = inc19 + R["tcc"]
    EHQ = keep(zh)[u]
    HG = {"low-income, hot 2018-2020 in county": P * li19 * hot("lst", "county"), "all low-income, 2015-2019": P * li19}
    EH = {}
    for gap in (0, .1, .2, .4):
        up, dn = swap(zh, gap, np.ones(nt, bool))
        EH[gap] = e = expand(up, dn)
        tag = f"swap by rank, data before 2021 | gap in mean rank above {gap / 2:.2f}"
        put(f"{tag} | residents who lose, %", 100 * dn.sum() / N)
        put(f"{tag} | reach, low-income in hot places, 2018-2020", reach(e, HG["low-income, hot 2018-2020 in county"]))
        put(f"{tag} | reach, all low-income, 2015-2019", reach(e, HG["all low-income, 2015-2019"]))
        for k, vv in HG.items():
            lead(f"{tag} | minus map | {k}", e, E, vv)
            if gap:
                lead(f"{tag} | minus full exchange | {k}", e, EH[0], vv)
            lead(f"{tag} | minus full replacement | {k}", e, EHQ, vv)
    for gap in (.1, .2, .4):
        kept(f"swap by rank, data before 2021 | gap {gap / 2:.2f}", EH[gap], EHQ, HG["low-income, hot 2018-2020 in county"], "low-income, hot 2018-2020 in county")


def other():
    """Part G: number of tests met; equal land."""
    b = d.qualifying.fillna("")
    nt_ = b.str.contains("Income").astype(int) + b.str.contains("Unemployment").astype(int)
    bc = d.county.str.contains("Baltimore city", case=False)
    for area, k in (("State", np.ones(len(d), bool)), ("Baltimore City", bc.to_numpy()), ("outside Baltimore City", ~bc.to_numpy())):
        tot = {}
        # land of one kind in a block group: redlining only (1 test), other tests (1 or 2), redlining and other tests (2 or 3)
        for kind, add in (("only", None), ("other", 0), ("both", 1)):
            cnt = np.ones(len(d), int) if add is None else np.maximum(nt_.to_numpy(), 1) + add
            for c in (1, 2, 3):
                i = (cnt == c) & k
                t0 = tot.setdefault(c, np.zeros(5))
                t0 += [(P * d["e_" + kind])[i].sum(), d["trees_" + kind][i].sum(), d["sites_" + kind][i].sum(), (P * li * d["e_" + kind])[i].sum(), 0]
                tot[c] = t0
        for c, (p, t1, s1, l1, _) in tot.items():
            put(f"{area} | {c} tests | residents, thousand", p / 1e3)
            put(f"{area} | {c} tests | low-income, %", 100 * l1 / max(p, 1))
            put(f"{area} | {c} tests | trees", t1)
            put(f"{area} | {c} tests | trees per 1,000", 1000 * t1 / max(p, 1))
            put(f"{area} | {c} tests | sites per 1,000", 1000 * s1 / max(p, 1))
    A = np.nan_to_num(land)
    need = A * np.clip(d.goal - d.canopy, 0, None)
    ta = agg(A)
    m2 = keep(R["income"] + R["canopy"], np.bincount(cty, agg(A * E)), ta)[u]
    for n, m in (("map", E), ("rule, equal residents", EQ), ("rule, equal land", m2)):
        put(f"{n} | residents, %", reach(m, P))
        put(f"{n} | land, km2", A @ m)
        put(f"{n} | land short of the canopy goal, km2", np.nansum(need * m))
        for k, v in G.items():
            put(f"{n} | reach | {k}", reach(m, v))
    for k, v in G.items():
        lead(f"rule, equal land, minus map | {k}", m2, E, v)
    # reach with intervals, for the first figure and the tables
    rows = []
    for k, v in G.items():
        rows.append((k, reach(EQ, v), *np.percentile(100 * (CT @ agg(EQ * v)) / (CT @ agg(v)), [2.5, 97.5])))
    pd.DataFrame(rows, columns="group estimate lo hi".split()).to_csv("md_program/revision_reach.csv", index=False, float_format="%.3f")
    # counties
    size = P @ E / P.sum()

    def cut(z):
        o, m = np.lexsort((tie, z)), np.zeros(nt)
        m[o[np.cumsum(q[o]) <= size * q.sum()]] = 1
        return m[u]
    a1 = T.assign(all=1)
    rs = {c: rank(a1, c, by="all").reindex(T.index).to_numpy() for c in ("income", "canopy", "poor")}
    rs["income"] = np.where(np.isnan(rs["income"]), rs["poor"], rs["income"])
    W = {"map": E, "county shares kept": EQ, "ranks within counties": cut(R["income"] + R["canopy"]), "ranks over the State": cut(rs["income"] + rs["canopy"])}
    rows = []
    for c, i in d.groupby("county").indices.items():
        for n, m in W.items():
            rows.append((c, P[i].sum(), n, 100 * P[i] @ m[i] / P[i].sum(), 100 * (P * li)[i] @ m[i] / (P * li)[i].sum(), 100 * P[i] @ (E * (1 - m))[i] / P[i].sum()))
    pd.DataFrame(rows, columns="county residents way eligible low_income_eligible lose".split()).to_csv("md_program/revision_counties.csv", index=False, float_format="%.2f")
    pd.DataFrame({"geoid": d.geoid, "map": E, "rule": EQ}).to_csv("md_program/revision_change.csv", index=False, float_format="%.4f")



def current():
    """The map in force in 2026 against the rule with the newest data (income ACS 2018-2022, 2020 tracts). Not in the plan; asked for by a reader."""
    i22 = pd.read_csv("data/national/acs22_b19013.dat", sep="|", dtype=str, usecols=["GEO_ID", "B19013_E001"]).set_index("GEO_ID").B19013_E001.astype(float)
    k, kn = pd.factorize(d.geoid.str[:11])
    n = len(kn)
    p = np.bincount(k, P, n)
    t = pd.DataFrame({"county": d.groupby(k).county.first(), "pop": p, "canopy": np.bincount(k, P * d.canopy, n) / p, "poor": -np.bincount(k, P * li, n) / p, "income": i22.reindex("1400000US" + pd.Series(kn)).to_numpy()})
    t["income"] = t.income.where(t.income > 0)
    r = {c: rank(t, c).reindex(t.index).to_numpy() for c in ("canopy", "poor", "income")}
    z = np.where(np.isnan(r["income"]), r["poor"], r["income"]) + r["canopy"]
    e = d.e2026.fillna(0).to_numpy()
    quota, m = pd.Series(P * e).groupby(d.county.to_numpy()).sum(), np.zeros(n)
    for c, i in t.groupby("county").indices.items():
        i = i[np.argsort(z[i], kind="stable")]
        m[i] = np.clip((quota[c] - (np.cumsum(p[i]) - p[i])) / p[i], 0, 1)
    m = m[k]
    put("size of the 2026 map", reach(e, P))
    for q_, v in {**G, "low-income, hot 2018-2020 in county": P * li * hot("lst", "county")}.items():
        put(f"reach of the 2026 map | {q_}", reach(e, v))
        lead(f"income and canopy minus the 2026 map | {q_}", m, e, v)


def curve():
    """Every combination of the choices that could have been made otherwise; the lead over the 2021 map in each."""
    size, rows = P @ E / P.sum(), []
    a1 = T.assign(all=1)
    free = {c: rank(a1, c, by="all").reindex(T.index).to_numpy() for c in ("income", "canopy", "tcc", "poor")}
    free["income"] = np.where(np.isnan(free["income"]), free["poor"], free["income"])

    def cut(z):
        o, m = np.lexsort((tie, z)), np.zeros(nt)
        s = np.cumsum(q[o])
        m[o] = np.clip((size * q.sum() - (s - q[o])) / np.maximum(q[o], 1e-9), 0, 1)
        return m[u]
    M = {}
    for can in ("canopy", "tcc"):
        for wt in (.3, .4, .5, .6, .7):
            z = (1 - wt) * R["income"] + wt * R[can]
            M["county shares kept", can, wt], M["ranks within counties", can, wt], M["ranks over the State", can, wt] = keep(z)[u], cut(z), cut((1 - wt) * free["income"] + wt * free[can])
    for h in ("heat", "lst"):
        for by in ("county", "ua", "all"):
            f = rank(d, h, by=by).reindex(d.index)
            for top in (.2, .25, 1 / 3):
                for yr, l in (("2020-2024", li), ("2015-2019", li19)):
                    v = P * l * (f >= 1 - top).to_numpy()
                    for (how, can, wt), m in M.items():
                        rows.append((how, can, wt, h, by, round(top, 2), yr, reach(m - E, v)))
    o = pd.DataFrame(rows, columns="counties canopy canopy_weight heat hot_within hot_share low_income lead".split())
    o.to_csv("md_program/revision_speccurve.csv", index=False, float_format="%.3f")
    print(len(o), "ways; lead min, quartiles, max", o.lead.quantile([0, .25, .5, .75, 1]).round(1).tolist(), "| above zero", (o.lead > 0).mean())
    print(o.groupby("counties").lead.describe().round(1).to_string())
    print(o.groupby(["heat", "hot_within"]).lead.median().round(1).to_string())
    for n, x in o.groupby("counties"):
        put(f"smallest lead | {n}", x.lead.min())
        put(f"median lead | {n}", x.lead.median())
        put(f"largest lead | {n}", x.lead.max())


if __name__ == "__main__":
    for f in sys.argv[1:] or ["before", "parts", "choice", "residents", "turnover", "other", "current", "curve"]:
        OUT.clear()
        print("\n==", f)
        globals()[f]()
        pd.DataFrame([r + (np.nan,) * (6 - len(r)) for r in OUT], columns="name estimate lo hi lo_blocks hi_blocks".split()).to_csv(f"md_program/revision_{f}.csv", index=False, float_format="%.3f")
