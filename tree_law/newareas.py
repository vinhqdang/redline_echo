"""The frozen equal-weight rule in urban areas that no earlier analysis here has used. Follows md_program/PLAN_revision.md, part A.
Inputs in data/national: Tree Equity Score 2026 by state (csv), ACS 2018-2022 tables, HUD public housing points, Census block groups.
Writes newareas.csv (pooled) and newareas_by_area.csv."""
import glob
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd

from analyse import cum_share

N = "data/national/"


def build():
    c = ["GEOID", "place", "state_abbr", "ua_name", "cbg_pop", "treecanopy", "pctpov", "temp_diff", "tes", "holc_grade"]
    d = pd.concat([pd.read_csv(zipfile.ZipFile(f).open(next(x for x in zipfile.ZipFile(f).namelist() if x.endswith(".csv"))), usecols=c, dtype={"GEOID": str}, na_values=[-9999]) for f in sorted(glob.glob(N + "tes_*.zip"))])
    d = d.rename(columns=dict(GEOID="geoid", state_abbr="st", ua_name="ua", cbg_pop="pop", treecanopy="canopy", pctpov="lowinc", temp_diff="heat"))
    d["geoid"] = d.geoid.str.zfill(12)
    d["md"] = d.ua.isin(set(d.ua[d.geoid.str.startswith("24")].dropna()))
    print("all", len(d), "states", d.st.nunique(), "| urban areas with a Maryland block group", d.ua[d.md].nunique())
    used = set(pd.read_csv("tree_law/blockgroups.csv", usecols=["ua"]).ua)
    d = d[d.ua.notna() & d.place.notna() & (d["pop"] > 0) & d.canopy.notna() & d.heat.notna() & d.lowinc.notna()]
    bad = d.ua.str.match(r"Baltimore, MD|Washington--Arlington, DC", na=False)
    print("urban areas excluded by name", sorted(d.ua[bad].unique()))
    d = d[~d.ua.isin(used) & ~bad]
    d["muni"] = d.place + ", " + d.st

    def acs(t, cols):
        x = pd.read_csv(f"{N}acs22_{t}.dat", sep="|", dtype=str, usecols=["GEO_ID"] + cols).set_index("GEO_ID").apply(pd.to_numeric, errors="coerce")
        return x.where(x >= 0)
    i, u = acs("b19013", ["B19013_E001"]).iloc[:, 0], acs("b23025", ["B23025_E003", "B23025_E005"])
    u = u.B23025_E005 / u.B23025_E003.where(u.B23025_E003 > 0)
    tr, s = "1400000US" + d.geoid.str[:11], "0400000US" + d.geoid.str[:2]
    d["income"] = i.reindex(tr).to_numpy()
    d["inc_ratio"], d["unemp_ratio"] = d.income / i.reindex(s).to_numpy(), u.reindex(tr).to_numpy() / u.reindex(s).to_numpy()
    print("tract income found", round(d.income.notna().mean(), 4), "unemployment", round(d.unemp_ratio.notna().mean(), 4))
    d = d[d.income.notna()]
    d = d[d.groupby("muni").geoid.transform("size") >= 20]
    g = gpd.read_file(f"zip://{N}bg500k.zip")[["GEOID", "geometry"]]
    h = pd.read_csv(N + "hud.csv")
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=gpd.points_from_xy(h.lon, h.lat), crs=4326).to_crs(g.crs), g, predicate="within")
    # Connecticut: the block group file has the old counties, the other sources the planning regions; tract and block group codes are the same
    key = lambda x: x.where(~x.str.startswith("09"), "09000" + x.str[5:])
    d["hud"] = key(d.geoid).isin(key(j.GEOID))
    # a municipality in several urban areas goes to the one with most of its residents
    d["ua"] = d.muni.map(d.groupby(["muni", "ua"])["pop"].sum().reset_index().sort_values("pop").groupby("muni").ua.last())
    return d.reset_index(drop=True)


def mid_share(d, col):
    """Share of the municipality's residents with a lower value, equal values sharing the middle, as rank() in md_program/analyse.py."""
    g = d.groupby(["muni", col])["pop"].sum()
    mid = (g.groupby(level=0).cumsum() - g / 2) / g.groupby(level=0).transform("sum")
    return mid.reindex(pd.MultiIndex.from_frame(d[["muni", col]])).to_numpy()


def compare(d, law, out, by, ties="code"):
    P, li = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy()
    v, vn = pd.factorize(d.geoid.str[:11] + d.muni)
    mean = lambda x: np.bincount(v, np.nan_to_num(x) * P) / np.maximum(np.bincount(v, P * ~np.isnan(x)), 1e-9)
    T = pd.DataFrame({"muni": d.groupby(v).muni.first(), "pop": np.bincount(v, P), "canopy": mean(d.canopy.to_numpy()), "tes": mean(d.tes.to_numpy(float)), "income": d.groupby(v).inc_ratio.first(), "geoid": vn})
    if T.income.isna().any():  # as in transfer.py
        T["m"] = mean(-li)
        T["income"] = np.where(T.income.isna(), np.nan, T.income)
    share = (lambda X, col: cum_share(X, col).to_numpy()) if ties == "code" else mid_share
    r = {k: share(T.assign(**{k: T[k].fillna(T[k].max())}), k) for k in ("canopy", "tes", "income")}
    if "m" in T:
        r["income"] = np.where(T.income.isna(), share(T, "m"), r["income"])
    p, tie = T["pop"].to_numpy(), np.random.default_rng(3).random(len(T))
    want = pd.Series(P * law).groupby(d.muni.to_numpy()).sum()

    def keep(z):
        o = np.zeros(len(p))
        for g, i in T.reset_index(drop=True).groupby("muni").indices.items():
            i = i[np.lexsort((tie[i], z[i]))]
            o[i] = np.clip((want[g] - (np.cumsum(p[i]) - p[i])) / np.maximum(p[i], 1), 0, 1)
        return o[v]

    W = {"Maryland's tests": law, "Tree Equity Score": keep(r["tes"]), "low canopy": keep(r["canopy"]), "low income": keep(r["income"]), "equal weight": keep(r["income"] + r["canopy"])}
    hot = share(d, "heat") >= .75
    G = {"low-income, hottest quarter": P * li * hot, "all low-income": P * li, "all, hottest quarter": P * hot}
    u, un = pd.factorize(d.ua)
    C = np.random.default_rng(4).multinomial(len(un), np.full(len(un), 1 / len(un)), 5000)
    s = lambda x: np.bincount(u, x, len(un))
    print(by, "| urban areas", len(un), "municipalities", d.muni.nunique(), "residents, million", round(P.sum() / 1e6, 1), "eligible %", round(100 * P @ law / P.sum(), 1))
    out.append((by, "size", "Maryland's tests", 100 * P @ law / P.sum(), np.nan, np.nan))
    A = pd.DataFrame({"ua": un, "pop": s(P), "eligible": 100 * s(P * law) / s(P)})
    e = W["equal weight"]
    for t, x in G.items():
        for k, m in W.items():
            f = lambda q: 100 * (C @ s(q * x)) / (C @ s(x))
            out.append((by, t, k, 100 * m @ x / x.sum(), *np.percentile(f(m), [2.5, 97.5])))
            if k != "equal weight":
                q = np.percentile(f(e) - f(m), [2.5, 97.5])
                out.append((by, t, "equal weight minus " + k, 100 * (e - m) @ x / x.sum(), *q))
                a = 100 * s((e - m) * x) / np.maximum(s(x), 1e-9)
                A[f"{t} | minus {k}"] = a
                out.append((by, t, f"equal weight minus {k}, median and quartiles of areas", np.median(a), *np.percentile(a, [25, 75])))
                out.append((by, t, f"equal weight minus {k}, areas ahead, %", 100 * np.mean(a > 1e-9), np.nan, np.nan))
                out.append((by, t, f"equal weight minus {k}, areas behind, %", 100 * np.mean(a < -1e-9), np.nan, np.nan))
    # partial exchange as in revision.py: the worst-ranked eligible tract against the best-ranked other one, municipality by municipality
    rg, ag, z = np.bincount(v, P * law, len(vn)), np.bincount(v, P * (1 - law), len(vn)), (r["income"] + r["canopy"]) / 2
    munis = T.reset_index(drop=True).groupby("muni").indices

    def exch(gap, z=z):
        up, dn, A_, B_ = np.zeros(len(vn)), np.zeros(len(vn)), ag.copy(), rg.copy()
        for g, i in munis.items():
            I, J = i[np.lexsort((tie[i], z[i]))], i[np.lexsort((-tie[i], -z[i]))]
            I, J = I[A_[I] > 1e-6], J[B_[J] > 1e-6]
            x = y = 0
            while x < len(I) and y < len(J) and z[J[y]] - z[I[x]] > gap:
                k = min(A_[I[x]], B_[J[y]])
                up[I[x]] += k
                dn[J[y]] += k
                A_[I[x]] -= k
                B_[J[y]] -= k
                x += int(A_[I[x]] <= 1e-6)
                y += int(B_[J[y]] <= 1e-6)
        f = np.where(rg[v] > 1e-9, 1 - dn[v] / np.maximum(rg[v], 1e-9), 1)
        return f * law + up[v] / np.maximum(ag[v], 1e-9) * (1 - law)

    def flows(tag, e):
        lose, gain = law * (1 - e), (1 - law) * e
        out.append((by, "residents who lose, %", tag, 100 * P @ lose / P.sum(), np.nan, np.nan))
        out.append((by, "low-income residents who lose, thousand", tag, (P * li) @ lose / 1e3, np.nan, np.nan))
        out.append((by, "low-income residents who gain, thousand", tag, (P * li) @ gain / 1e3, np.nan, np.nan))
    e0 = W["equal weight"]
    flows("equal weight", e0)
    x2 = P * li * ~hot  # low-income residents outside the hottest quarter
    rr = lambda q, x: 100 * (C @ s(q * x)) / (C @ s(x))

    def outside(tag, m):
        out.append((by, "low-income residents not in hottest quarter, net change from law, thousand", tag, (x2 @ (m - law)) / 1e3, np.nan, np.nan))

    def outside_reach(tag, m):
        out.append((by, "low-income, not hottest quarter", f"{tag} minus Maryland's tests", 100 * (m - law) @ x2 / x2.sum(), *np.percentile(rr(m, x2) - rr(law, x2), [2.5, 97.5])))
    outside("equal weight", e0)
    outside_reach("equal weight", e0)
    for gap in (0, .05, .1, .2, .3, .4):
        ex, tag = exch(gap), f"exchange, gap {gap:.2f}"
        flows(tag, ex)
        outside(tag, ex)
        if gap == .2:
            outside_reach(tag, ex)
        if gap in (.05, .1, .2):
            x = G["low-income, hottest quarter"]
            dx, df = rr(ex, x) - rr(law, x), rr(e0, x) - rr(law, x)
            px, pf = 100 * (ex - law) @ x / x.sum(), 100 * (e0 - law) @ x / x.sum()
            out.append((by, "low-income, hottest quarter", f"{tag}, share of the full gain kept, %", 100 * px / pf, *np.percentile(100 * dx / df, [2.5, 97.5])))
            out.append((by, "low-income, hottest quarter", f"{tag}, gain minus three quarters of the full gain", px - .75 * pf, *np.percentile(dx - .75 * df, [2.5, 97.5])))
        for t, x in G.items():
            f = lambda q: 100 * (C @ s(q * x)) / (C @ s(x))
            out.append((by, t, tag, 100 * ex @ x / x.sum(), *np.percentile(f(ex), [2.5, 97.5])))
            for k, m in (("Maryland's tests", law), ("full replacement", e0)):
                out.append((by, t, f"{tag} minus {k}", 100 * (ex - m) @ x / x.sum(), *np.percentile(f(ex) - f(m), [2.5, 97.5])))
        if gap == 0:
            print(by, "| sanity: gap 0 and equal weight, residents who lose %", [float(round(100 * P @ (law * (1 - y_)) / P.sum(), 2)) for y_ in (ex, e0)], "reach, three groups", [[float(round(100 * y_ @ g_ / g_.sum(), 2)) for g_ in G.values()] for y_ in (ex, e0)])

    # zero gap against full replacement, by municipality; tract totals are by tract within municipality
    def zg(tag, a_, b_):
        out.append((by, "zero gap against full replacement", f"residents whose eligibility differs{tag}, %", 100 * (P * np.abs(a_ - b_)).sum() / P.sum(), np.nan, np.nan))
        out.append((by, "zero gap against full replacement", f"difference in tract totals{tag}, %", 100 * np.abs(np.bincount(v, P * (a_ - b_), len(vn))).sum() / P.sum(), np.nan, np.nan))
    ex0 = exch(0)
    zg("", ex0, e0)
    zb = z + 1e-9 * (np.argsort(np.argsort(tie)) / (len(T) - 1))  # both ways on the same scores without ties; sums of ranks that tie can differ in the last digit
    zg(", tie-broken", exch(0, zb), keep(zb))
    mg = (e0 > 0) & (e0 < 1)  # the marginal tract of each municipality
    out.append((by, "zero gap against full replacement", "residents differing in marginal tracts, %", 100 * (P * np.abs(ex0 - e0))[mg].sum() / P.sum(), np.nan, np.nan))
    out.append((by, "zero gap against full replacement", "residents differing in all other tracts, %", 100 * (P * np.abs(ex0 - e0))[~mg].sum() / P.sum(), np.nan, np.nan))

    # room to change: urban areas and municipalities, law against equal weight
    mm = pd.DataFrame({"ua": u, "muni": d.muni.to_numpy(), "P": P, "L": P * law}).groupby(["ua", "muni"]).sum()
    flat = ((mm.L / mm.P <= 1e-9) | (mm.L / mm.P >= 1 - 1e-9)).groupby(level=0).all()
    sP, a_ = s(P), A["low-income, hottest quarter | minus Maryland's tests"].to_numpy()
    dl, hc = s(P * np.abs(e0 - law)), s(P * li * hot * np.abs(e0 - law))
    someone, lv = dl >= 1e-6 * sP, np.abs(a_) <= 1e-9
    nb = lambda name, val: out.append((by, "room to change", name, val, np.nan, np.nan))
    nb("urban areas, number", len(un))
    nb("urban areas, law at 0% or 100% in every municipality, number", int(flat.sum()))
    nb("urban areas, equal weight equal to law for all residents, number", int((~someone).sum()))
    nb("level areas in low-income, hottest quarter, number", int(lv.sum()))
    nb("level areas, nobody changes, number", int((lv & ~someone).sum()))
    nb("level areas, no low-income hottest-quarter residents change status although others change, number", int((lv & someone & (hc < 1e-6 * sP)).sum()))
    nb("level areas, offsetting changes, number", int((lv & someone & (hc >= 1e-6 * sP)).sum()))
    nb("areas where someone changes, number", int(someone.sum()))
    nb("areas where someone changes, ahead, %", 100 * np.mean(a_[someone] > 1e-9))
    nb("areas where someone changes, behind, %", 100 * np.mean(a_[someone] < -1e-9))
    qf, pm_ = pd.Series(P * law).groupby(d.muni.to_numpy()).sum() / pd.Series(P).groupby(d.muni.to_numpy()).sum(), pd.Series(P).groupby(d.muni.to_numpy()).sum()
    fl = (qf <= 1e-9) | (qf >= 1 - 1e-9)
    nb("municipalities with quota 0% or 100%, number", int(fl.sum()))
    nb("municipalities with quota 0% or 100%, residents, %", 100 * pm_[fl].sum() / P.sum())
    return A.assign(set=by)


if __name__ == "__main__":
    out, d = [], build()
    law = lambda x: ((x.inc_ratio <= .75) | (x.unemp_ratio > 1) | x.hud).to_numpy(float)
    A = [compare(d, law(d), out, "new areas"), compare(d, law(d), out, "new areas, tied values share a rank", ties="mid")]
    print("block groups with a HOLC grade", round(100 * d.holc_grade.notna().mean(), 1), "%")
    # the planned sample against Maryland's block groups; the strict sample must have none of them
    ma = pd.read_csv("md_program/blockgroups.csv", usecols=["geoid", "ua"], dtype={"geoid": str})
    ov = d[d.geoid.isin(ma.geoid)]
    print("planned sample, overlap with Maryland file: block groups", len(ov), "| residents", round(ov["pop"].sum()), "| urban areas", sorted(ov.ua.unique()))
    s = d[~d["md"]].reset_index(drop=True)
    assert not set(s.geoid) & set(ma.geoid)
    assert not set(s.ua) & set(ma.ua.dropna())
    print("strict sample: urban areas", s.ua.nunique(), "| block groups", len(s), "| residents, million", round(s["pop"].sum() / 1e6, 2))
    A.append(compare(s, law(s), out, "new areas, none in Maryland"))
    # the 51 areas used before, one by one
    from analyse import clauses, load
    b = load()
    b = b[~b.ua.str.contains("Baltimore|Washington")].reset_index(drop=True)
    c = clauses(b)
    A.append(compare(b, np.maximum(c["income75"] | c["unemp1"] | c["housing"], b.d_share.fillna(0)).astype(float), out, "51 areas used before"))
    o = pd.DataFrame(out, columns="areas group way estimate lo hi".split())
    o.to_csv("tree_law/newareas.csv", index=False, float_format="%.3f")
    pd.concat(A).to_csv("tree_law/newareas_by_area.csv", index=False, float_format="%.3f")
    print(o.to_string(float_format=lambda x: f"{x:.2f}"))
