"""Build the Los Angeles precinct file for the pre-registered analysis in la_votes/PLAN.md.

Run from the repository root:  python3 la_votes/build.py

Inputs (copied into data/la_votes/, which is git-ignored):
- la2016.gpkg, la2018.gpkg (from prepare_precincts.py): precinct polygons, EPSG:4326, precinct code in column Cnsld.
  Source: Registrar ArcGIS layers, URL base https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/
- la16/, la18/: Registrar precinct results (.xls); rows with TYPE == 'TOTAL' are used.
- acs/: ACS 2012-2016 summary file sequences 0002, 0005, 0043, 0059, 0103, 0104 (estimate files),
  geography header g.csv, and TIGER 2016 block groups (bg.zip).
- data/holc_forms/mi.json (HOLC polygons) and data/holc_forms/ads_all.json (1939 area descriptions).
- NLCD tree canopy 2016 (nlcd_tcc_conus_2016_v2021-4) through the MRLC WCS, cached in data/la_votes/nlcd/.

Outputs:
- la_votes/precincts_2016.csv, la_votes/precincts_2018.csv: one row per sampled precinct.
- data/la_votes/hand_check.csv: 60 HOLC forms (seed 1) with form text and automatic nuisance code, for hand reading.
"""

import glob
import json
import os
import random
import re
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
from rasterio.features import rasterize
from shapely.geometry import box

D = "data/la_votes"
OUT = "la_votes"
LAYERS = {"canopy": "nlcd_tcc_conus_2016_v2021-4"}
WCS = ("https://www.mrlc.gov/geoserver/mrlc_download/wcs?service=WCS&version=2.0.1&request=GetCoverage"
       "&coverageId=mrlc_download__{}&subset=X({},{})&subset=Y({},{})&format=image/geotiff")
UA = {"User-Agent": "python-client/1.0"}
CRS_AREA = 26911  # area and distance work
CRS_RAS = 5070    # NLCD native grid
MIN_VOTES = 100
MIN_COV = 0.5
TILE_M = 25000
CELL_M = 5000
SEED = 1

# ---------------------------------------------------------------- nuisance coding
TERMS = {
    "industry": r"\bindustr\w*|\bfactor(?:y|ies)\b|\bmanufactur\w*|\brefiner(?:y|ies)\b|\boil (?:wells?|fields?|derricks?)\b|\bgas ?works\b",
    "rail": r"\brail(?:roads?|ways?|s|yards?)?\b",
    "smoke_odor": r"\bsmok\w*|\bsoot\w*|\bsmudg\w*|\bodou?rs?\b|\bsmells?\b|\bfumes?\b|\bstench\w*",
    "flood_lowland": r"\bflood\w*|\binundat\w*|\boverflow\w*|\blow[- ]?lands?\b|\blow[- ]?lying\b|\bswamp\w*|\bmarsh\w*",
}
TERM_RE = {k: re.compile(v, re.I) for k, v in TERMS.items()}
NEG_RE = re.compile(
    r"\b(?:no|not|none|never|nor|neither|without|absence|absent|free|freedom|lack|lacks|lacking|devoid|nil|negligible)\b",
    re.I)
CLAUSE_RE = re.compile(r"[.;!?|]|\b(?:but|however|although|though|while|whereas|except|yet)\b", re.I)


def nuisance(text):
    """Return (1/0, matched categories). A keyword counts only in a clause with no negation word
    (clauses are split at . ; : ! ? | and contrast words; commas do not split)."""
    hits = set()
    for clause in CLAUSE_RE.split(text or ""):
        if not clause or NEG_RE.search(clause):
            continue
        for name, rx in TERM_RE.items():
            if rx.search(clause):
                hits.add(name)
    return int(bool(hits)), ";".join(sorted(hits))


def nuisance_strict(text):
    """Extra check: ignore occupations (all text before "Terrain:") and the Pacific Electric passenger line."""
    t = re.split(r"\bterrain\b", text or "", maxsplit=1, flags=re.I)[-1]
    return nuisance(re.sub(r"pacific electric(?: rail\w*)?", "", t, flags=re.I))[0]


def form_text(form):
    """All string values of one 1939 form, excluding the county header (key '0')."""
    out = []

    def walk(o):
        if isinstance(o, str):
            if o.strip():
                out.append(o.strip())
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk({k: v for k, v in form["areaDesc"].items() if k != "0"})
    return " | ".join(out)


# ---------------------------------------------------------------- votes
def one(pattern):
    m = glob.glob(os.path.join(D, pattern))
    assert len(m) == 1, (pattern, m)
    return m[0]


def read_votes(path):
    raw = pd.read_excel(path, header=None, nrows=12)
    hdr = next(i for i in range(12) if "PRECINCT" in [str(x).strip() for x in raw.iloc[i]])
    d = pd.read_excel(path, header=hdr)
    d.columns = [str(c).strip() for c in d.columns]
    d = d[d["TYPE"].astype(str).str.strip() == "TOTAL"].copy()
    d["PRECINCT"] = d["PRECINCT"].astype(str).str.strip()
    d["LOCATION"] = d["LOCATION"].astype(str).str.strip()
    assert not d["PRECINCT"].duplicated().any(), path
    return d


def read_polys(year):
    g = pyogrio.read_dataframe(f"{D}/la{year}.gpkg", columns=["Cnsld"])
    g["pid"] = g["Cnsld"].astype(str).str.strip()
    g = g.drop(columns="Cnsld").to_crs(CRS_AREA)
    g["geometry"] = g.geometry.make_valid()
    assert not g["pid"].duplicated().any(), year
    return g


# ---------------------------------------------------------------- HOLC
def holc_layer():
    feats = json.load(open(f"data/holc_forms/mi.json"))["features"]
    rows = []
    for f in feats:
        p = f["properties"]
        if p["state"] == "CA" and p["city"] == "Los Angeles":
            rows.append(dict(label=str(p["label"]).strip(), grade=p["grade"], category=p["category"],
                             geometry=shape_valid(f["geometry"])))
    g = gpd.GeoDataFrame(rows, geometry="geometry", crs=4326).to_crs(CRS_AREA)
    return g


def shape_valid(geom):
    from shapely.geometry import shape
    from shapely.validation import make_valid
    return make_valid(shape(geom))


def holc_overlap(p, graded):
    """Share of each precinct inside graded HOLC areas, and the grade/label covering most of it."""
    pieces = gpd.overlay(p[["pid", "geometry"]], graded[["label", "grade", "geometry"]], how="intersection",
                         keep_geom_type=True)
    pieces["a"] = pieces.geometry.area
    cov = pieces.dissolve(by="pid").geometry.area
    # grade covering most of the graded area, then the largest area (form) of that grade
    pieces["ga"] = pieces.groupby(["pid", "grade"])["a"].transform("sum")
    dom = pieces.sort_values(["ga", "a"]).groupby("pid").tail(1).set_index("pid")[["label"]]
    area = p.set_index("pid").geometry.area
    cov_frac = (cov.reindex(area.index).fillna(0) / area)
    return cov_frac, dom["label"].reindex(area.index)


def forms_la():
    a = json.load(open("data/holc_forms/ads_all.json"))
    la = [x for x in a if x[0] == ["CA", "Los Angeles"]]
    assert len(la) == 1
    return la[0][3]


# ---------------------------------------------------------------- canopy
def get_tile(x0, x1, y0, y1):
    tag = f"{x0}_{x1}_{y0}_{y1}"
    path = f"{D}/nlcd/canopy_{tag}.tif"
    for t in range(4):
        if not os.path.exists(path):
            r = urllib.request.Request(WCS.format(LAYERS["canopy"], x0, x1, y0, y1), headers=UA)
            try:
                b = urllib.request.urlopen(r, timeout=180).read()
                if b[:2] in (b"II", b"MM"):
                    open(path, "wb").write(b)
            except Exception:
                time.sleep(2 ** t)
        if os.path.exists(path):
            with rasterio.open(path) as d:
                a = d.read(1).astype(float)
                return np.where(a > 100, np.nan, a), d.transform
    raise RuntimeError(path)


def canopy_by_precinct(polys):
    """Mean NLCD tree canopy (%) per precinct over 30 m pixels. Pixel centres first; precincts with no
    centre pixel fall back to all_touched rasterisation. polys: GeoDataFrame in EPSG:5070."""
    n = len(polys)
    geoms = polys.geometry.values
    x0, y0, x1, y1 = polys.total_bounds
    tiles = [(x, y, x + TILE_M, y + TILE_M)
             for x in np.arange(np.floor(x0 / TILE_M) * TILE_M, x1, TILE_M)
             for y in np.arange(np.floor(y0 / TILE_M) * TILE_M, y1, TILE_M)]
    sidx = polys.sindex

    def run(all_touched, which):
        def do(t):
            ids = sidx.query(box(*t), predicate="intersects")
            ids = np.array([i for i in ids if which[i]], dtype=int)
            s = np.zeros(n + 1)
            c = np.zeros(n + 1)
            if len(ids) == 0:
                return s, c
            arr, tr = get_tile(int(round(t[0])), int(round(t[2])), int(round(t[1])), int(round(t[3])))
            lab = rasterize([(geoms[i], i + 1) for i in ids], out_shape=arr.shape, transform=tr,
                            fill=0, all_touched=all_touched, dtype="int32")
            ok = (lab > 0) & np.isfinite(arr)
            s += np.bincount(lab[ok], weights=arr[ok], minlength=n + 1)
            c += np.bincount(lab[ok], minlength=n + 1)
            return s, c

        S = np.zeros(n + 1)
        C = np.zeros(n + 1)
        with ThreadPoolExecutor(4) as ex:
            for s, c in ex.map(do, tiles):
                S += s
                C += c
        return S[1:], C[1:]

    all_true = np.ones(n, dtype=bool)
    S, C = run(False, all_true)
    method = np.where(C > 0, "centre", "")
    need = C == 0
    if need.any():
        S2, C2 = run(True, need)
        S = np.where(need, S2, S)
        C = np.where(need, C2, C)
        method = np.where(need & (C > 0), "all_touched", method)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(C > 0, S / C, np.nan)
    return pd.DataFrame({"canopy_pct": mean, "canopy_npix": C, "canopy_method": method}, index=polys.index)


# ---------------------------------------------------------------- ACS
ACS_TABLES = {  # table: (sequence, 1-based field of cell 1, number of cells)
    "B01001": ("0002", 7, 49), "B03002": ("0005", 38, 21), "B15003": ("0043", 125, 25),
    "B19013": ("0059", 177, 1), "B25003": ("0103", 11, 3), "B25024": ("0104", 65, 11),
}


def read_seq(table):
    seq, start, n = ACS_TABLES[table]
    z = zipfile.ZipFile(f"{D}/acs/{seq}.zip")
    name = [x for x in z.namelist() if x.startswith("e") and x.endswith(".txt")][0]
    e = pd.read_csv(z.open(name), header=None, dtype=str, encoding="latin-1", low_memory=False)
    cells = e.iloc[:, start - 1:start - 1 + n].apply(pd.to_numeric, errors="coerce")
    cells.columns = [f"c{k}" for k in range(1, n + 1)]
    cells.index = e.iloc[:, 5].str.strip()  # LOGRECNO
    return cells


def acs_blockgroups():
    geo = pd.read_csv(f"{D}/acs/g.csv", header=None, dtype=str, encoding="latin-1", low_memory=False)
    geo = geo[(geo[2] == "150") & (geo[9] == "06") & (geo[10] == "037")].copy()
    gcol = [c for c in geo.columns if geo[c].astype(str).str.startswith("15000US06037").any()][0]
    geo = pd.DataFrame({"lrn": geo[4].str.strip(), "geoid": geo[gcol].str[-12:]})
    geo = geo.set_index("lrn")
    with ThreadPoolExecutor(4) as ex:
        seqs = dict(zip(ACS_TABLES, ex.map(read_seq, ACS_TABLES)))
    t = pd.DataFrame(index=geo.index)
    t["pop"] = seqs["B01001"]["c1"]
    t["male65"] = seqs["B01001"][[f"c{k}" for k in range(20, 26)]].sum(axis=1, min_count=6)
    t["female65"] = seqs["B01001"][[f"c{k}" for k in range(44, 50)]].sum(axis=1, min_count=6)
    t["age65"] = t.male65 + t.female65
    t["black"] = seqs["B03002"]["c4"]
    t["asian"] = seqs["B03002"]["c6"]
    t["hisp"] = seqs["B03002"]["c12"]
    t["bach"] = seqs["B15003"][["c22", "c23", "c24", "c25"]].sum(axis=1, min_count=4)
    t["educ25"] = seqs["B15003"]["c1"]
    t["logmed"] = np.log(seqs["B19013"]["c1"].where(seqs["B19013"]["c1"] > 0))  # negative codes = missing
    t["occ"] = seqs["B25003"]["c1"]
    t["owner"] = seqs["B25003"]["c2"]
    t["units"] = seqs["B25024"]["c1"]
    t["det1"] = seqs["B25024"]["c2"]
    t = t.join(geo[["geoid"]])
    t = t.reset_index(drop=True)
    tig = pyogrio.read_dataframe(f"/vsizip/{os.path.abspath(D)}/acs/bg.zip/tl_2016_06_bg.shp", columns=["GEOID"])
    tig = tig[tig["GEOID"].str.startswith("06037")].copy()
    tig = tig.to_crs(CRS_AREA)
    tig["area_bg"] = tig.geometry.area
    bg = tig.merge(t, left_on=tig["GEOID"].str[-12:], right_on="geoid", how="inner")
    return bg


def area_weight(prec, bg):
    """Area-weighted census counts for each precinct. Log income is population-weighted (missing excluded)."""
    cnt = ["pop", "age65", "black", "asian", "hisp", "bach", "educ25", "occ", "owner", "units", "det1"]
    ov = gpd.overlay(prec[["pid", "geometry"]], bg[["area_bg", "logmed", *cnt, "geometry"]],
                     how="intersection", keep_geom_type=True)
    ov["frac"] = ov.geometry.area / ov["area_bg"]
    out = pd.DataFrame(index=prec["pid"].values)
    for c in cnt:
        out[c] = (ov[c] * ov["frac"]).groupby(ov["pid"]).sum(min_count=1)
    w = ov["pop"] * ov["frac"]
    ok = ov["logmed"].notna() & w.notna()
    num = (ov["logmed"] * w)[ok].groupby(ov["pid"][ok]).sum()
    den = w[ok].groupby(ov["pid"][ok]).sum()
    out["logmed_inc"] = num / den
    return out


# ---------------------------------------------------------------- crosswalk
def clinton_xwalk(p18, p16):
    q = p16[["pid", "geometry", "pres_hc", "pres_dt"]].rename(columns={"pid": "pid16"})
    q["area16"] = q.geometry.area
    ov = gpd.overlay(p18[["pid", "geometry"]], q[["pid16", "area16", "pres_hc", "pres_dt", "geometry"]],
                     how="intersection", keep_geom_type=True)
    f = ov.geometry.area / ov["area16"]
    hc = (ov["pres_hc"] * f).groupby(ov["pid"]).sum()
    dt = (ov["pres_dt"] * f).groupby(ov["pid"]).sum()
    return (hc / (hc + dt)).reindex(p18["pid"].values)


# ---------------------------------------------------------------- main
def main():
    t0 = time.time()
    A = read_votes(one("la16/COUNTY_MEASURE_A_*"))
    M = read_votes(one("la16/METRO_TRANSP_AUTH_-_MEAS_M_*"))
    P = read_votes(one("la16/PRES_AND_VICE_PRES_*"))
    W = read_votes(one("la18/LA_CO_FLOOD_CONTROL-W_*"))
    assert A["YES"].sum() == 2363405 and A["NO"].sum() == 791939, "Measure A totals do not reconcile"
    assert W["YES"].sum() == 1805050 and W["NO"].sum() == 793890, "Measure W totals do not reconcile"
    print("Totals reconcile: A yes/no", A["YES"].sum(), A["NO"].sum(), "| W yes/no", W["YES"].sum(), W["NO"].sum())
    print("Measure M yes/no (not asserted in plan):", M["YES"].sum(), M["NO"].sum())
    print("Municipality values with 'LOS ANG':", sorted(A.loc[A.LOCATION.str.contains("LOS ANG"), "LOCATION"].unique()))
    print("Ballots A vs M identical by precinct:", bool((A.set_index("PRECINCT")["BALLOTS CAST"]
                                                        == M.set_index("PRECINCT")["BALLOTS CAST"]).all()))

    # vote tables keyed by precinct code
    A2 = A[["PRECINCT", "LOCATION", "BALLOTS CAST", "YES", "NO"]].set_axis(
        ["pid", "muni", "ballots", "A_yes", "A_no"], axis=1)
    M2 = M[["PRECINCT", "YES", "NO"]].set_axis(["pid", "M_yes", "M_no"], axis=1)
    P2 = P[["PRECINCT", "HILLARY CLINTON", "DONALD J TRUMP"]].set_axis(["pid", "pres_hc", "pres_dt"], axis=1)
    W2 = W[["PRECINCT", "LOCATION", "BALLOTS CAST", "YES", "NO"]].set_axis(
        ["pid", "muni", "ballots", "W_yes", "W_no"], axis=1)

    p16 = read_polys(2016)
    p18 = read_polys(2018)
    p16 = p16.merge(A2, on="pid", how="left").merge(M2, on="pid", how="left").merge(P2, on="pid", how="left")
    p18 = p18.merge(W2, on="pid", how="left")
    print(f"\n2016 polygons {len(p16)}; matched to Measure A {p16.A_yes.notna().sum()}, "
          f"M {p16.M_yes.notna().sum()}, president {p16.pres_hc.notna().sum()}")
    print(f"2018 polygons {len(p18)}; matched to Measure W {p18.W_yes.notna().sum()}")
    vote_pids_16 = set(A2.pid)
    vote_pids_18 = set(W2.pid)
    print("Vote precincts not on 2016 map:", len(vote_pids_16 - set(p16.pid)),
          "(ballots", int(A2.loc[~A2.pid.isin(p16.pid), "ballots"].sum()), "; ballot-group placeholders:",
          int((~A2.pid.isin(p16.pid) & A2.muni.str.startswith("BALLOT GROUP")).sum()), ")")
    print("Vote precincts not on 2018 map:", len(vote_pids_18 - set(p18.pid)),
          "(ballots", int(W2.loc[~W2.pid.isin(p18.pid), "ballots"].sum()), "; ballot-group placeholders:",
          int((~W2.pid.isin(p18.pid) & W2.muni.str.startswith("BALLOT GROUP")).sum()), ")")
    print("2018 map precincts without votes:", int(p18.W_yes.isna().sum()),
          "(of which with area >0 m2 and no ballot-group match in votes)")

    holc = holc_layer()
    graded = holc[holc["grade"].isin(list("ABCD"))].copy()
    print(f"\nHOLC LA areas {len(holc)}; graded A-D {len(graded)}; ungraded {len(holc) - len(graded)} "
          f"({', '.join(holc.loc[~holc.index.isin(graded.index), 'category'])})")
    forms = forms_la()
    print("HOLC labels without a form:", sorted(set(holc.label) - set(forms)), "| forms without area:",
          sorted(set(forms) - set(holc.label)))
    assert len(set(holc.label)) == len(holc)

    # ----- step 1: precinct overlap with HOLC and vote threshold
    def sample(p, year, need):
        steps = [f"{year}: polygons on map = {len(p)}"]
        p = p[p[need[0]].notna()].copy()
        steps.append(f"  matched to vote file = {len(p)}")
        cov, lab = holc_overlap(p, graded)
        p["holc_cov"] = p.pid.map(cov)
        p["holc_label"] = p.pid.map(lab)
        p = p[p["holc_cov"] >= MIN_COV].copy()
        steps.append(f"  >= {MIN_COV:.0%} inside graded HOLC areas = {len(p)}")
        return p, steps

    s16, steps16 = sample(p16, 2016, ["A_yes"])
    s16 = s16[(s16.A_yes + s16.A_no >= MIN_VOTES) & (s16.M_yes + s16.M_no >= MIN_VOTES)
              & s16.M_yes.notna() & s16.pres_hc.notna()].copy()
    steps16.append(f"  Measure A and M each >= {MIN_VOTES} votes, and president matched = {len(s16)}")
    s18, steps18 = sample(p18, 2018, ["W_yes"])
    s18 = s18[(s18.W_yes + s18.W_no >= MIN_VOTES)].copy()
    steps18.append(f"  Measure W >= {MIN_VOTES} votes = {len(s18)}")
    print("\n".join(steps16))
    print("\n".join(steps18))

    s16 = s16.set_index("pid", drop=False)
    s18 = s18.set_index("pid", drop=False)

    # ----- census controls (area-weighted from block groups)
    bg = acs_blockgroups()
    print(f"\nBlock groups LA County matched to ACS: {len(bg)}; ACS population total = {bg['pop'].sum():,.0f}")
    assert 9.9e6 < bg["pop"].sum() < 10.2e6, "LA County population check failed"
    ac16 = area_weight(s16[["pid", "geometry"]], bg)
    ac18 = area_weight(s18[["pid", "geometry"]], bg)
    print(f"ACS weights done; sample 2016 population total = {ac16['pop'].sum():,.0f}")

    # ----- canopy
    c16 = s16.to_crs(CRS_RAS)
    c16 = canopy_by_precinct(gpd.GeoDataFrame(geometry=c16.geometry.values, crs=CRS_RAS)).set_index(s16.index)
    c18 = s18.to_crs(CRS_RAS)
    c18 = canopy_by_precinct(gpd.GeoDataFrame(geometry=c18.geometry.values, crs=CRS_RAS)).set_index(s18.index)
    print(f"canopy done in {time.time() - t0:.0f}s")

    # ----- 2016 base table for the 2018 crosswalk (all 2016 precincts with votes)
    p16_v = p16[p16.pres_hc.notna()].set_index("pid", drop=False)
    xw18 = clinton_xwalk(s18, p16_v.reset_index(drop=True))
    xw18.index = s18.index

    # ----- nuisance from the dominant HOLC form
    def nuis(labels):
        out_code, out_terms, out_text = [], [], []
        for lab in labels:
            if pd.isna(lab) or lab not in forms:
                out_code.append(np.nan)
                out_terms.append("")
                out_text.append("")
                continue
            t = form_text(forms[lab])
            c, terms = nuisance(t)
            out_code.append(c)
            out_terms.append(terms)
            out_text.append(t)
        return out_code, out_terms, out_text

    def assemble(s, year, acs, can, xw=None):
        d = pd.DataFrame(index=s.index)
        d["year"] = year
        d["pid"] = s.pid
        d["muni"] = s.muni
        d["area_km2"] = s.geometry.area / 1e6
        d["cx"] = s.geometry.centroid.x
        d["cy"] = s.geometry.centroid.y
        d["cell5km"] = (np.floor(d.cx / CELL_M).astype(int).astype(str) + "_"
                        + np.floor(d.cy / CELL_M).astype(int).astype(str))
        d["ballots"] = s.ballots
        d["holc_cov"] = s.holc_cov
        d["holc_label"] = s.holc_label
        d["nuisance_strict"] = [nuisance_strict(form_text(forms[x])) if x in forms else np.nan for x in s.holc_label]
        d["grade"] = d["holc_label"].map(dict(zip(graded.label, graded.grade)))
        code, terms, text = nuis(d["holc_label"].values)
        d["nuisance"] = code
        d["nuisance_terms"] = terms
        d["form_text"] = text
        d = d.join(can)
        d = d.join(acs[["logmed_inc"]])
        pop = acs["pop"]
        d["acs_pop"] = pop
        d["log_density"] = np.log(pop / d.area_km2)
        d["sh_black"] = acs["black"] / pop
        d["sh_asian"] = acs["asian"] / pop
        d["sh_hisp"] = acs["hisp"] / pop
        d["sh_bach"] = acs["bach"] / acs["educ25"]
        d["sh_65p"] = acs["age65"] / pop
        d["sh_owner"] = acs["owner"] / acs["occ"]
        d["sh_1unit_det"] = acs["det1"] / acs["units"]
        if xw is not None:
            d["clinton2p"] = xw
        return d

    # ----- 2016
    d16 = assemble(s16, 2016, ac16, c16)
    d16["clinton2p"] = s16.pres_hc / (s16.pres_hc + s16.pres_dt)
    d16["A_yes"] = s16.A_yes
    d16["A_no"] = s16.A_no
    d16["M_yes"] = s16.M_yes
    d16["M_no"] = s16.M_no
    d16["A_share_pts"] = 100 * s16.A_yes / (s16.A_yes + s16.A_no)
    d16["M_share_pts"] = 100 * s16.M_yes / (s16.M_yes + s16.M_no)
    d16["diff_pts"] = d16.A_share_pts - d16.M_share_pts
    d16["pres_hc"] = s16.pres_hc
    d16["pres_dt"] = s16.pres_dt

    # ----- 2018
    d18 = assemble(s18, 2018, ac18, c18, xw18)
    d18["W_yes"] = s18.W_yes
    d18["W_no"] = s18.W_no
    d18["W_share_pts"] = 100 * s18.W_yes / (s18.W_yes + s18.W_no)

    for name, d in [("2016", d16), ("2018", d18)]:
        d.drop(columns=["form_text"]).to_csv(f"{OUT}/precincts_{name}.csv", index=False, float_format="%.6g")
        print(f"\nwrote {OUT}/precincts_{name}.csv: {len(d)} rows")
        miss = d.drop(columns=["form_text"]).isna().sum()
        print("missing values in sample (count):")
        print(miss[miss > 0].to_string())

    # ----- hand-check sample
    labels = sorted(forms)
    pick = random.Random(SEED).sample(labels, 60)
    hc = pd.DataFrame({"label": pick})
    hc["grade"] = hc.label.map(dict(zip(holc.label, holc.grade)))
    hc["form_text"] = [form_text(forms[x]) for x in pick]
    c_, t_ = zip(*[nuisance(x) for x in hc.form_text])
    hc["nuisance_auto"] = c_
    hc["nuisance_terms"] = t_
    hc["nuisance_hand"] = ""
    hc.to_csv(f"{D}/hand_check.csv", index=False)
    print(f"\nwrote {D}/hand_check.csv: 60 forms (seed {SEED}), hand column left blank")
    all_codes = [nuisance(form_text(forms[x]))[0] for x in labels]
    print(f"automatic nuisance code across all {len(labels)} LA forms: {sum(all_codes)} positive")
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    os.makedirs(f"{D}/nlcd", exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    main()
