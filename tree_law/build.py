"""Build tree_law/blockgroups.csv: one row per block group for the eligibility study (see PLAN.md).

Run from the repository root:  python3 -B tree_law/build.py
Inputs are read from data/tree_law/ and data/holc_forms/mi.json; HUD points are fetched once
to data/tree_law/hud_ph.csv if that file is missing.
"""
import random
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import pyproj
import requests
import shapely

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "tree_law"
OUT = ROOT / "tree_law" / "blockgroups.csv"
HOLC = ROOT / "data" / "holc_forms" / "mi.json"
HUD_CSV = D / "hud_ph.csv"
HUD_LAYER = ("https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/"
             "Public_Housing_Developments/FeatureServer/0/query")
EQ = 5070
NODATA = -9999
GRADES = ["A", "B", "C", "D"]
NUMERIC = ["cbg_pop", "land_area", "treecanopy", "tc_goal", "pctpov", "pctpoc", "tes", "temp_diff",
           "_veg1500", "_tot1500", "ua_pop"]
SEED = 20261222


def log(*a):
    print(*a, flush=True)


def fix_geoms(geoms):
    """make_valid, then keep only polygon parts of any GeometryCollection result."""
    g = shapely.make_valid(np.asarray(geoms, dtype=object))
    for i in np.where(shapely.get_type_id(g) == 7)[0]:
        polys = [p for p in g[i].geoms if p.geom_type in ("Polygon", "MultiPolygon")]
        g[i] = shapely.union_all(polys) if polys else shapely.Polygon()
    return g


# ---------- HUD public housing points ----------
def fetch_hud():
    if HUD_CSV.exists():
        log(f"HUD: reusing {HUD_CSV.relative_to(ROOT)}")
        return pd.read_csv(HUD_CSV)
    rows, offset = [], 0
    while True:
        params = dict(where="1=1", outFields="OBJECTID,DEVELOPMENT_CODE,PD_STATUS_TYPE_CODE",
                      returnGeometry="true", outSR=4326, orderByFields="OBJECTID",
                      resultOffset=offset, resultRecordCount=2000, f="json")
        r = requests.get(HUD_LAYER, params=params, headers={"User-Agent": "python-client/1.0"}, timeout=180)
        r.raise_for_status()
        j = r.json()
        if "error" in j:
            raise RuntimeError(j["error"])
        feats = j.get("features", [])
        if not feats:
            break
        for f in feats:
            a, g = f["attributes"], f.get("geometry") or {}
            rows.append((a.get("OBJECTID"), a.get("DEVELOPMENT_CODE"), a.get("PD_STATUS_TYPE_CODE"),
                         g.get("x"), g.get("y")))
        offset += len(feats)
    hud = pd.DataFrame(rows, columns=["objectid", "development_code", "status", "lon", "lat"])
    hud.to_csv(HUD_CSV, index=False)
    log(f"HUD: fetched {len(hud)} records -> {HUD_CSV.relative_to(ROOT)}")
    return hud


# ---------- Step 1: HOLC shares per block group, per state ----------
def load_holc():
    h = gpd.read_file(HOLC)
    h = h[h.geometry.notna()].copy()
    h["grade"] = h["grade"].astype("string").str.strip()
    h = h[h["grade"].isin(GRADES)].to_crs(EQ)
    h["geometry"] = fix_geoms(h.geometry.values)
    return h[["state", "grade", "geometry"]].reset_index(drop=True)


def shp_in_zip(zpath):
    names = [n for n in zipfile.ZipFile(zpath).namelist()
             if n.lower().endswith(".shp") and not n.startswith("__MACOSX")]
    assert len(names) == 1, (zpath, names)
    return f"/vsizip/{zpath}/{names[0]}"


def state_block_groups(zpath):
    g = pyogrio.read_dataframe(shp_in_zip(zpath), columns=None)
    return g.to_crs(EQ)


def process_state(zpath, holc, pts):
    g = state_block_groups(zpath)
    abbr = g["state_abbr"].mode().iloc[0]
    geoms = fix_geoms(g.geometry.values)
    area = shapely.area(geoms)
    n = len(g)
    acc = np.zeros((n, 4))
    hs = holc[holc.state == abbr]
    if len(hs):
        dis = hs.dissolve("grade")  # overlapping polygons of one grade are merged first
        hg = fix_geoms(dis.geometry.values)
        gidx = np.array([GRADES.index(x) for x in dis.index])
        tree = shapely.STRtree(geoms)
        qi, ti = tree.query(hg, predicate="intersects")
        inter = shapely.intersection(geoms[ti], hg[qi])
        np.add.at(acc, (ti, gidx[qi]), shapely.area(inter))
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.clip(acc / area[:, None], 0, 1)
    share[area == 0] = np.nan
    hud = np.zeros(n, dtype=int)
    if len(pts):
        tree = shapely.STRtree(geoms)
        _, ti = tree.query(pts, predicate="intersects")
        hud[ti] = 1
    out = pd.DataFrame(g.drop(columns="geometry"))
    out["geoid"] = out["GEOID"].astype(str)
    out["a_share"], out["b_share"], out["c_share"], out["d_share"] = share.T
    out["hud"] = hud
    return out


# ---------- Step 3 helpers ----------
def tract_lookup(bg, codes11, vals):
    """Value for each block group from a tract-keyed source (11-digit GEOID). TES, ACS 2022 and SVI 2022
    all use the same Connecticut planning-region codes, so no county recoding is needed."""
    s11 = pd.Series(vals, index=codes11)
    s11 = s11[~s11.index.duplicated()]
    k11 = bg["geoid"].str[:11]
    return s11.reindex(k11).to_numpy(dtype=float), k11.isin(s11.index).to_numpy()


def read_acs(name):
    t = pd.read_csv(D / name, sep="|", dtype=str)
    t.columns = [c.strip() for c in t.columns]
    return t


def clean_acs(s):
    v = pd.to_numeric(s, errors="coerce")
    return v.where(v >= 0)


def main():
    # ---- HUD points
    hud = fetch_hud()
    n_hud_raw = len(hud)
    hud = hud.dropna(subset=["lon", "lat"])
    n_hud_nogeom = n_hud_raw - len(hud)
    tr = pyproj.Transformer.from_crs(4326, EQ, always_xy=True)
    px, py = tr.transform(hud["lon"].to_numpy(float), hud["lat"].to_numpy(float))
    pts = shapely.points(px, py)
    log(f"HUD points: {n_hud_raw} in layer/file, {n_hud_nogeom} without geometry, {len(hud)} used")

    # ---- Step 1
    holc = load_holc()
    log(f"HOLC polygons graded A-D: {len(holc)} (states: {holc.state.nunique()})")
    zips = sorted((D / "tes26").glob("*.zip"))
    frames = []
    for z in zips:
        frames.append(process_state(str(z), holc, pts))
        log(f"  state {z.stem.upper()}: {len(frames[-1])} block groups")
    bg = pd.concat(frames, ignore_index=True)
    bg = bg.drop(columns=["GEOID"])
    for c in NUMERIC:
        if c in bg:
            bg[c] = pd.to_numeric(bg[c], errors="coerce").where(lambda x: x != NODATA)
    bg["graded"] = bg[["a_share", "b_share", "c_share", "d_share"]].sum(axis=1, min_count=1)
    log(f"STAGE 0: {len(bg)} block groups, {bg['state_abbr'].nunique()} states, "
        f"{bg.groupby(['place', 'state_abbr'], dropna=False).ngroups} municipalities (place, state_abbr)")
    log(f"  ua_name values: {bg['ua_name'].nunique()}; place missing: {bg['place'].isna().sum()}")
    ej_vals = bg["ej_disadva"].astype(str).value_counts(dropna=False).to_dict()
    log(f"  ej_disadva raw values: {ej_vals}")
    holc_vals = bg["holc_grade"].astype(str).value_counts(dropna=False).to_dict()
    log(f"  holc_grade raw values: {holc_vals}")

    # ---- Step 3 joins (run on every block group so every state gets a match rate)
    inc = read_acs("acs/b19013.dat")
    inc_v = clean_acs(inc["B19013_E001"])
    lab = read_acs("acs/b23025.dat")
    lf, unemp = clean_acs(lab["B23025_E003"]), clean_acs(lab["B23025_E005"])
    rate = unemp / lf.where(lf > 0)
    tract_rows = inc["GEO_ID"].str.startswith("1400000US").to_numpy()
    state_rows = inc["GEO_ID"].str.startswith("0400000US").to_numpy()
    lab_tract = lab["GEO_ID"].str.startswith("1400000US").to_numpy()
    lab_state = lab["GEO_ID"].str.startswith("0400000US").to_numpy()
    assert (inc["GEO_ID"].to_numpy()[tract_rows] == lab["GEO_ID"].to_numpy()[lab_tract]).all()

    inc_codes = inc["GEO_ID"].str[9:].to_numpy()[tract_rows]
    inc_tr = inc_v.to_numpy()[tract_rows]
    st_med = pd.Series(inc_v.to_numpy()[state_rows], index=inc["GEO_ID"].str[9:].to_numpy()[state_rows])
    st_rate = pd.Series(rate.to_numpy()[lab_state], index=lab["GEO_ID"].str[9:].to_numpy()[lab_state])
    tr_rate = rate.to_numpy()[lab_tract]

    med, med_found = tract_lookup(bg, inc_codes, inc_tr)
    trate, rate_found = tract_lookup(bg, inc_codes, tr_rate)
    stfips = bg["geoid"].str[:2]
    bg["inc_ratio"] = med / st_med.reindex(stfips).to_numpy(dtype=float)
    bg["unemp_ratio"] = trate / st_rate.reindex(stfips).to_numpy(dtype=float)

    svi = pd.read_csv(D / "svi.csv", dtype={"FIPS": str}, encoding="utf-8-sig",
                      usecols=["FIPS", "RPL_THEMES"])
    svi_codes = svi["FIPS"].str.strip().to_numpy()
    svi_v = pd.to_numeric(svi["RPL_THEMES"], errors="coerce").where(lambda x: x != -999).to_numpy()
    bg["svi"], svi_found = tract_lookup(bg, svi_codes, svi_v)

    # match-rate table: found = tract key present in the source; ok = key present and value not missing
    mr = pd.DataFrame({"st": bg["state_abbr"], "inc_found": med_found, "inc_ok": ~np.isnan(med),
                       "unemp_found": rate_found, "unemp_ok": ~np.isnan(trate),
                       "svi_found": svi_found, "svi_ok": ~np.isnan(bg["svi"].to_numpy())})
    mr_state = mr.groupby("st").agg(n=("st", "size"), inc_ok=("inc_ok", "mean"), inc_found=("inc_found", "mean"),
                                    unemp_ok=("unemp_ok", "mean"), unemp_found=("unemp_found", "mean"),
                                    svi_ok=("svi_ok", "mean"), svi_found=("svi_found", "mean"))
    log("MATCH RATES by state (share of block groups; *_found = tract key present in source, "
        "*_ok = key present and value not missing):")
    log(mr_state.round(4).to_string())
    log(f"MATCH RATES overall: income {mr.inc_ok.mean():.4f} (found {mr.inc_found.mean():.4f}); "
        f"unemployment {mr.unemp_ok.mean():.4f} (found {mr.unemp_found.mean():.4f}); "
        f"SVI {mr.svi_ok.mean():.4f} (found {mr.svi_found.mean():.4f})")
    low = mr_state[(mr_state[["inc_ok", "unemp_ok", "svi_ok"]] < 0.97).any(axis=1)]
    log(f"States below 97% on at least one join: {list(low.index)}")
    log(f"Block groups with no income ratio because state median missing: "
        f"{int(np.isnan(st_med.reindex(stfips).to_numpy(dtype=float)).sum())}")

    # ---- Step 2 filters (sequential counts)
    log(f"  block groups with no place (no municipality, dropped): {int(bg['place'].isna().sum())}")
    bg = bg[bg["place"].notna()].copy()
    bg["muni"] = bg["place"] + "|" + bg["state_abbr"]
    g = bg.groupby("muni")
    stats = pd.DataFrame({
        "n_bg": g.size(),
        "graded_ok": g["graded"].apply(lambda x: bool((x >= 0.05).any())),
        "veg_cov": g["_veg1500"].apply(lambda x: x.notna().mean()),
    })
    log(f"STEP 2 start: {len(stats)} municipalities, {len(bg)} block groups")
    keep = stats.index[stats["graded_ok"]]
    log(f"  >=1 BG with graded share >=0.05: {len(keep)} municipalities, "
        f"{int(bg['muni'].isin(keep).sum())} block groups")
    keep2 = stats.index[stats["graded_ok"] & (stats["n_bg"] >= 20)]
    log(f"  and >=20 BGs: {len(keep2)} municipalities, {int(bg['muni'].isin(keep2).sum())} block groups")
    keep3 = stats.index[stats["graded_ok"] & (stats["n_bg"] >= 20) & (stats["veg_cov"] >= 0.9)]
    log(f"  and _veg1500 present for >=90% of BGs: {len(keep3)} municipalities")
    sel = bg[bg["muni"].isin(keep3)].copy()
    log(f"  block groups in those municipalities: {len(sel)}")
    n0 = len(sel)
    sel = sel[sel["_veg1500"].notna()]
    log(f"  dropped missing _veg1500: {n0 - len(sel)} -> {len(sel)}")
    n0 = len(sel)
    sel = sel[sel["treecanopy"].notna()]
    log(f"  dropped missing treecanopy: {n0 - len(sel)} -> {len(sel)}")
    n0 = len(sel)
    sel = sel[sel["cbg_pop"].fillna(0) > 0]
    log(f"  dropped zero/missing cbg_pop: {n0 - len(sel)} -> {len(sel)}")
    log(f"STEP 2 result: {sel['muni'].nunique()} municipalities, {sel['ua_name'].nunique()} urban areas, "
        f"{len(sel)} block groups, {sel['state_abbr'].nunique()} states")

    # ---- Step 4 output
    ej = sel["ej_disadva"].astype(str).str.strip().str.lower()
    # the TES field holds only "Yes" or blank; blank is read as not a disadvantaged community
    epa = ej.map({"yes": 1, "true": 1, "1": 1}).fillna(0).astype(int)
    out = pd.DataFrame({
        "geoid": sel["geoid"].values,
        "place": sel["place"].values,
        "st": sel["state_abbr"].values,
        "ua": sel["ua_name"].values,
        "pop": sel["cbg_pop"].values,
        "poc": sel["pctpoc"].values,
        "lowinc": sel["pctpov"].values,
        "canopy": sel["treecanopy"].values,
        "goal": sel["tc_goal"].values,
        "source": sel["cnpysource"].values,
        "tes": sel["tes"].values,
        "heat": sel["temp_diff"].values,
        "epa": epa.values,
        "holc_tes": sel["holc_grade"].values,
        "veg15": sel["_veg1500"].values,
        "tot15": sel["_tot1500"].values,
        "a_share": sel["a_share"].values,
        "b_share": sel["b_share"].values,
        "c_share": sel["c_share"].values,
        "d_share": sel["d_share"].values,
        "inc_ratio": sel["inc_ratio"].values,
        "unemp_ratio": sel["unemp_ratio"].values,
        "svi": sel["svi"].values,
        "hud": sel["hud"].values,
    })
    out["epa"] = out["epa"].astype("Int64")
    out["pop"] = out["pop"].astype("Int64")
    for c in out.columns:
        if out[c].dtype.kind == "f":
            out[c] = out[c].map(lambda x: float(f"{x:.5g}") if pd.notna(x) else np.nan)
    out["pop"] = out["pop"].astype("Int64")
    out.to_csv(OUT, index=False)
    log(f"WROTE {OUT.relative_to(ROOT)}: {len(out)} rows, {out.shape[1]} columns")
    log("MISSING per column:")
    log(out.isna().sum().to_string())
    assert out["geoid"].is_unique, "duplicate geoid"
    log("No duplicate geoid: OK")

    # ---- Verification
    log("Agreement: d_share>=0.5 vs TES holc_grade=='D' (final rows):")
    dflag = out["d_share"] >= 0.5
    tflag = out["holc_tes"].astype(str).str.strip() == "D"
    log(pd.crosstab(dflag, tflag, rownames=["d_share>=.5"], colnames=["holc_tes=='D'"]).to_string())
    alld = bg["d_share"] >= 0.5
    allt = bg["holc_grade"].astype(str).str.strip() == "D"
    log(f"  all block groups: agree {int((alld == allt).sum())} of {len(bg)} "
        f"({(alld == allt).mean():.4f}); d>=.5 only {int((alld & ~allt).sum())}; holc D only {int((~alld & allt).sum())}")
    log(f"HUD points used: {len(hud)}; block groups with hud=1 in full table: {int(bg['hud'].sum())}, "
        f"in output: {int(out['hud'].sum())}")

    spot_checks(out)


def spot_checks(out):
    """Recompute five random rows from raw files, bypassing the code paths used above."""
    rng = random.Random(SEED)
    picks = out.sample(5, random_state=rng.randrange(10**6))
    hold = gpd.read_file(HOLC)
    hold = hold[hold.geometry.notna()].copy()
    hold["grade"] = hold["grade"].astype(str).str.strip()
    hold = hold.to_crs(EQ)
    for _, r in picks.iterrows():
        gid = r["geoid"]
        z = D / "tes26" / f"{r['st'].lower()}.zip"
        raw = pyogrio.read_dataframe(shp_in_zip(str(z)), where=f"GEOID = '{gid}'", read_geometry=True)
        assert len(raw) == 1, gid
        raw = raw.to_crs(EQ)
        poly = shapely.make_valid(raw.geometry.values[0])
        hsub = hold[(hold.state == r["st"]) & hold.grade.isin(GRADES)]
        shares = {}
        for gr in GRADES:
            gp = hsub[hsub.grade == gr].geometry.values
            if len(gp) == 0:
                shares[gr] = 0.0
                continue
            u = shapely.union_all(shapely.make_valid(gp))
            shares[gr] = shapely.area(shapely.intersection(poly, u)) / shapely.area(poly)
        tes_ok = {
            "pop": int(raw["cbg_pop"].iloc[0]) == r["pop"],
            "veg15": abs(raw["_veg1500"].iloc[0] - r["veg15"]) < 1e-3 * max(1, abs(r["veg15"])),
            "canopy": abs(raw["treecanopy"].iloc[0] - r["canopy"]) < 1e-3 * max(1, abs(r["canopy"])),
            "tes": abs(raw["tes"].iloc[0] - r["tes"]) < 1e-3 * max(1, abs(r["tes"])),
            "d_share": abs(shares["D"] - r["d_share"]) < 1e-3,
            "c_share": abs(shares["C"] - r["c_share"]) < 1e-3,
        }
        k11 = gid[:11]
        acs_hits = {}
        with open(D / "acs/b19013.dat", encoding="utf-8") as f:
            for line in f:
                if line.startswith("1400000US" + k11 + "|"):
                    acs_hits["tract"] = line.strip()
                if line.startswith("0400000US" + gid[:2] + "|"):
                    acs_hits["state"] = line.strip()
        med_t = float(acs_hits["tract"].split("|")[1]) if "tract" in acs_hits else np.nan
        med_s = float(acs_hits["state"].split("|")[1])
        inc_raw = med_t / med_s if med_t >= 0 else np.nan
        svi_raw = np.nan
        with open(D / "svi.csv", encoding="utf-8-sig") as f:
            header = f.readline().strip().split(",")
            i_f, i_r = header.index("FIPS"), header.index("RPL_THEMES")
            for line in f:
                p = line.rstrip("\n").split(",")
                if p[i_f] == k11:
                    v = float(p[i_r]) if p[i_r] not in ("", "-999") else np.nan
                    svi_raw = v
                    break
        hud_pts = pd.read_csv(HUD_CSV).dropna(subset=["lon", "lat"])
        hx, hy = pyproj.Transformer.from_crs(4326, EQ, always_xy=True).transform(
            hud_pts["lon"].to_numpy(float), hud_pts["lat"].to_numpy(float))
        hud_raw = int(shapely.intersects(poly, shapely.points(hx, hy)).any())
        log(f"SPOT CHECK {gid} ({r['st']}, {r['place']}):")
        log(f"  shapefile vs output: {tes_ok}")
        log(f"  HOLC shares raw D/C = {shares['D']:.5f}/{shares['C']:.5f}, output = "
            f"{r['d_share']:.5f}/{r['c_share']:.5f}")
        log(f"  income ratio raw {inc_raw:.5f} vs output {r['inc_ratio']:.5f}; "
            f"svi raw {svi_raw} vs output {r['svi']}; hud raw {hud_raw} vs output {r['hud']}")


if __name__ == "__main__":
    main()
