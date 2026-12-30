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
    print("all", len(d), "states", d.st.nunique())
    used = set(pd.read_csv("tree_law/blockgroups.csv", usecols=["ua"]).ua)
    d = d[d.ua.notna() & d.place.notna() & (d["pop"] > 0) & d.canopy.notna() & d.heat.notna() & d.lowinc.notna()]
    d = d[~d.ua.isin(used) & ~d.ua.str.contains("Baltimore|Washington, DC")]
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


def compare(d, law, out, by):
    P, li = d["pop"].to_numpy(float), d.lowinc.fillna(0).to_numpy()
    v, vn = pd.factorize(d.geoid.str[:11] + d.muni)
    mean = lambda x: np.bincount(v, np.nan_to_num(x) * P) / np.maximum(np.bincount(v, P * ~np.isnan(x)), 1e-9)
    T = pd.DataFrame({"muni": d.groupby(v).muni.first(), "pop": np.bincount(v, P), "canopy": mean(d.canopy.to_numpy()), "tes": mean(d.tes.to_numpy(float)), "income": d.groupby(v).inc_ratio.first(), "geoid": vn})
    if T.income.isna().any():  # as in transfer.py
        T["m"] = mean(-li)
        T["income"] = np.where(T.income.isna(), np.nan, T.income)
    r = {k: cum_share(T.assign(**{k: T[k].fillna(T[k].max())}), k).to_numpy() for k in ("canopy", "tes", "income")}
    if "m" in T:
        r["income"] = np.where(T.income.isna(), cum_share(T, "m"), r["income"])
    p, tie = T["pop"].to_numpy(), np.random.default_rng(3).random(len(T))
    want = pd.Series(P * law).groupby(d.muni.to_numpy()).sum()

    def keep(z):
        o = np.zeros(len(p))
        for g, i in T.reset_index(drop=True).groupby("muni").indices.items():
            i = i[np.lexsort((tie[i], z[i]))]
            o[i] = np.clip((want[g] - (np.cumsum(p[i]) - p[i])) / np.maximum(p[i], 1), 0, 1)
        return o[v]

    W = {"Maryland's tests": law, "Tree Equity Score": keep(r["tes"]), "low canopy": keep(r["canopy"]), "low income": keep(r["income"]), "equal weight": keep(r["income"] + r["canopy"])}
    hot = (cum_share(d, "heat") >= .75).to_numpy()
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
    return A.assign(set=by)


if __name__ == "__main__":
    out, d = [], build()
    law = ((d.inc_ratio <= .75) | (d.unemp_ratio > 1) | d.hud).to_numpy(float)
    A = [compare(d, law, out, "new areas")]
    print("block groups with a HOLC grade", round(100 * d.holc_grade.notna().mean(), 1), "%")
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
