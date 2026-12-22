"""Where the trees of Maryland's program went. Follows md_program/PLAN.md. Reads tracts.csv and blockgroups.csv, writes results.csv."""
import numpy as np
import pandas as pd
from rdrobust import rdbwselect, rdrobust

S_INC, DRAWS = 84805, 2000
OUT = []


def put(part, name, est, lo=np.nan, hi=np.nan, n=np.nan):
    OUT.append((part, name, est, lo, hi, n))
    print(f"{part:22} {name:62} {est:9.3f} [{lo:.3f}, {hi:.3f}] {n}")


def rank(d, col, by="county"):
    """Share of the county's residents in block groups with a value at most this one; ties share the middle."""
    d = d[d[col].notna()]
    g = d.groupby([by, col])["pop"].sum()
    top = g.groupby(level=0).cumsum()
    mid = (top - g / 2) / g.groupby(level=0).transform("sum")
    return pd.Series(mid.reindex(pd.MultiIndex.from_frame(d[[by, col]])).to_numpy(), index=d.index)


def discontinuities():
    t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}, keep_default_na=True)
    t = t[(t["pop"] > 0) & t.income.notna() & t.unemp.notna()].copy()
    line = .75 * S_INC
    ue = STATE_U
    lo_inc, hi_u = t.income <= line, t.unemp.round(1) > ue
    t["rule"] = lo_inc | hi_u | (t.redlined == 1)
    put("map check", "tracts where the official map agrees with the two tests and redlining", 100 * (t.rule == (t.on2021 == 1)).mean(), n=len(t))
    k = 1000 / t["pop"]
    t["any"], t["rate"], t["srate"] = 100. * (t.sites > 0), np.arcsinh(t.trees * k), np.arcsinh(t.sites * k)
    t["raw"], t["sraw"] = t.trees * k, t.sites * k
    t["vrate"], t["vany"], t["dens"] = np.arcsinh(t.vtrees * k), 100. * (t.vsites > 0), np.log(t["pop"] / t.area_km2)
    a = t[~hi_u & (t.redlined != 1)].assign(run=lambda d: (line - d.income) / t.income.std(), side="income")
    b = t[~lo_inc & (t.redlined != 1)].assign(run=lambda d: (d.unemp - ue - .05) / t.unemp.std(), side="unemployment")
    s = pd.concat([a, b], ignore_index=True)
    for nm, d in (("both tests", s), ("income test", a), ("unemployment test", b)):
        for y, lab in (("any", "any program planting, points"), ("raw", "trees per 1,000"), ("sraw", "sites per 1,000"), ("rate", "trees per 1,000 (asinh)"), ("srate", "sites per 1,000 (asinh)"), ("vany", "placebo: any voucher tree, points"),
                       ("vrate", "placebo: voucher trees per 1,000 (asinh)"), ("canopy", "balance: canopy"), ("veg15", "balance: shade"), ("lowinc", "balance: low income"), ("dens", "balance: log density")):
            q = d[d[y].notna()]
            try:
                h = float(rdbwselect(q[y], q.run, cluster=q.geoid).bws.iloc[0, 0])
            except Exception as e:
                print(nm, lab, "failed:", e)
                continue
            for m in ((.5, 1, 2) if y in ("any", "rate") else (1,)):
                r = rdrobust(q[y], q.run, h=h * m, b=h * m * 1.5, cluster=q.geoid)
                put("jump, " + nm, lab + ("" if m == 1 else f", bandwidth x{m}"), r.coef.iloc[0, 0], r.ci.iloc[2, 0], r.ci.iloc[2, 1], int(sum(r.N_h)))


def load():
    """Urban block groups. Eligibility on the 2021 map is e_any, the share of the area on it; trees count as eligible where they stand."""
    d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str, "tract10": str})
    d = d[d.canopy.notna()].reset_index(drop=True)
    for v in ("sites", "trees", "vsites", "vtrees"):
        d[v + "_on"] = d[[f"{v}_{k}" for k in ("only", "both", "other")]].sum(axis=1)
    return d


def shares():
    d = load()
    for c, x in (("canopy", "canopy"), ("veg15", "shade"), ("heat", "heat"), ("tes", "tes")):
        d["r_" + x] = rank(d, c)
    d["low"] = d.r_canopy <= .25
    d["dark"] = np.where(d.r_shade.notna(), d.r_shade <= .25, np.nan)
    d["hot"] = d.r_heat >= .75
    d["tesq"] = d.r_tes <= .25
    d["target"] = d["pop"] * d.lowinc.fillna(0) * d.dark
    el = d.e_any.to_numpy()
    print("block groups", len(d), "| residents", d["pop"].sum(), "| eligible", round(100 * d["pop"] @ el / d["pop"].sum(), 1), "%")
    for v in ("sites", "trees", "vsites", "vtrees"):
        put("where", f"{v}: share on eligible tracts", 100 * d[v + "_on"].sum() / d[v].sum(), n=int(d[v].sum()))
    put("where", "residents: share on eligible tracts", 100 * d["pop"] @ el / d["pop"].sum(), n=len(d))
    u, un = pd.factorize(d.tract10.fillna("none"))
    r = np.random.default_rng(1)
    C = np.array([np.bincount(r.integers(0, len(un), len(un)), minlength=len(un)) for _ in range(DRAWS)])

    def ratio(a, b, w, base, keep):
        """keep is a share of the area for residents; weights are already counted on it. (share of a's weight w where flag b) / (share of residents where flag b), both within keep"""
        z = [np.bincount(u, x, len(un)) for x in (w * b * (keep > 0), w * (keep > 0), base * b * keep, base * keep)]
        f = lambda q: (100 * q[0] / q[1], 100 * q[2] / q[3], (q[0] / q[1]) / (q[2] / q[3]))
        e, s = f([x.sum() for x in z]), f([C @ x for x in z])
        for nm, i in (("share of " + a, 0), ("share of residents", 1), ("ratio, " + a, 2)):
            yield nm, e[i], *np.nanpercentile(s[i], [2.5, 97.5])

    P = d["pop"].to_numpy(float)
    flags = {"least canopy quarter": d.low, "least shaded quarter": d.dark, "hottest quarter": d.hot, "lowest Tree Equity Score quarter": d.tesq}
    for lab, fl in flags.items():
        ok = fl.notna().to_numpy()
        b = fl.fillna(0).to_numpy(float)
        for w, base, keep in (("trees_on", P, el), ("sites_on", P, el), ("vtrees", P, np.ones(len(d))), ("vsites", P, np.ones(len(d)))):
            for nm, *x in ratio(w, b, d[w].to_numpy(float), base, keep * ok):
                put("eligible, " + lab if keep is el else "voucher, " + lab, nm, *x, int(((keep > 0) & ok).sum()))
    ok = d.dark.notna().to_numpy()
    b, li = d.dark.fillna(0).to_numpy(float), d.lowinc.fillna(0).to_numpy()
    for w in ("trees", "sites"):
        for nm, *x in ratio(w, b * li, d[w + "_on"].to_numpy(float), P, el * ok):
            put("eligible, target", nm, *x)
    for a, e in {"Baltimore City": "Baltimore city", "Prince George's": "Prince George", "Montgomery": "Montgomery"}.items():
        g = d.county.str.contains(e, case=False)
        for w in ("trees", "sites"):
            for nm, *x in ratio(w, d.low.to_numpy(float), d[w + "_on"].to_numpy(float), P, el * g.to_numpy()):
                put("by county, " + a, nm, *x, int(((el > 0) & g).sum()))
    g = ~d.county.str.contains("Baltimore city|Prince George|Montgomery", case=False)
    for w in ("trees", "sites"):
        for nm, *x in ratio(w, d.low.to_numpy(float), d[w + "_on"].to_numpy(float), P, el * g.to_numpy()):
            put("by county, the rest", nm, *x, int(((el > 0) & g).sum()))
    # canopy tenths within eligible land
    q = np.ceil(d.r_canopy * 10).clip(1, 10)
    for k in range(1, 11):
        m = (q == k).to_numpy()
        put("eligible, canopy tenth", f"{k}: trees per 1,000 residents", 1000 * d.trees_on[m].sum() / (P * el)[m].sum(), n=int(m.sum()))
        put("eligible, canopy tenth", f"{k}: sites per 1,000 residents", 1000 * d.sites_on[m].sum() / (P * el)[m].sum(), n=int(m.sum()))
    # rules fixed earlier, and canopy alone at the size of the map
    for part, s, tcol in (("rules, Baltimore, shade", d[ok].reset_index(drop=True), "dark"), ("rules, State, heat", d[d.heat.notna()].reset_index(drop=True), "hot")):
        P, T = s["pop"].to_numpy(float), (s["pop"] * s.lowinc.fillna(0) * s[tcol].astype(float)).to_numpy(float)
        R = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}).set_index("geoid").unemp.reindex(s.tract10).to_numpy()
        size = P @ s.e_any / P.sum()
        rules = {"official map": s.e_any, "canopy lowest 50% or high unemployment": (s.r_canopy <= .5) | (R > 1.5 * STATE_U), "canopy lowest 30% or public housing": (s.r_canopy <= .3) | (s.hud == 1),
                 "canopy alone, size of the map": s.r_canopy <= size}
        u2, un2 = pd.factorize(s.tract10)
        C2 = np.array([np.bincount(r.integers(0, len(un2), len(un2)), minlength=len(un2)) for _ in range(DRAWS)])
        f = lambda m, x: 100 * (C2 @ np.bincount(u2, m * x, len(un2))) / (C2 @ np.bincount(u2, x, len(un2)))
        b0 = f(rules["official map"].to_numpy(), T)
        for nm, m in rules.items():
            m = np.asarray(m, float)
            z = f(m, T)
            put(part, nm + ": reach", 100 * m @ T / T.sum(), *np.percentile(z, [2.5, 97.5]))
            put(part, nm + ": size", 100 * m @ P / P.sum())
            put(part, nm + ": reach minus official map", 100 * m @ T / T.sum() - 100 * rules["official map"] @ T / T.sum(), *np.percentile(z - b0, [2.5, 97.5]))
            for v in ("trees", "sites"):
                put(part, nm + f": program {v} on land it makes eligible", 100 * (s[v + "_on"].sum() if nm == "official map" else (s[v] * m).sum()) / s[v].sum(), n=int(s[v].sum()))


if __name__ == "__main__":
    a = pd.read_csv("data/md_program/acs19_b23025.dat", sep="|").set_index("GEO_ID").loc["0400000US24"]
    STATE_U = round(100 * a.B23025_E005 / a.B23025_E003, 1)
    print("state unemployment", STATE_U)
    discontinuities()
    shares()
    pd.DataFrame(OUT, columns="part name estimate lo hi n".split()).to_csv("md_program/results.csv", index=False, float_format="%.4f")
