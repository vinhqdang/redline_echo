"""Build tracts.csv and blockgroups.csv for the Maryland planting analysis from the inputs in data/."""
import numpy as np
import shapely
import pandas as pd
import geopandas as gpd
from scipy.spatial import cKDTree

D = 'data/md_program'
T = 'data/tree_law'
OUT = 'md_program'
CRS = 'EPSG:5070'
NEAR_M = 500.0
SQMI_KM2 = 2.589988110336
VOUCHER = ['dnr_MarylandersPlantTrees', 'dnr-marylanders']
TES_NUM = {'canopy': 'treecanopy', 'goal': 'tc_goal', 'veg15': '_veg1500',
           'heat': 'temp_diff', 'lowinc': 'pctpov', 'poc': 'pctpoc', 'tes': 'tes'}
MISSING = -9999
PROGS = {'cbt': ('sites', 'trees'), 'voucher': ('vsites', 'vtrees'), 'other': ('osites', 'otrees')}


def num(s):
    # negative codes are missing in the ACS files
    v = pd.to_numeric(s, errors='coerce')
    return v.where(v >= 0)


def read_acs(name, cols):
    df = pd.read_csv(f'{D}/{name}', sep='|', dtype=str, usecols=['GEO_ID'] + cols)
    for c in cols:
        df[c] = num(df[c])
    df = df.set_index('GEO_ID')
    assert df.index.is_unique, name
    return df


def assign(pts, polys, key):
    # key of the polygon holding each point; else of the nearest polygon within NEAR_M; else NaN
    hit = gpd.sjoin(pts[['geometry']], polys[[key, 'geometry']], how='left', predicate='intersects')
    multi = int(hit.index.duplicated().sum())
    hit = hit[~hit.index.duplicated(keep='first')].reindex(pts.index)
    out = hit[key].astype(object)
    how = pd.Series(np.where(out.notna(), 'in polygon', ''), index=pts.index)
    miss = out.isna()
    if miss.any():
        near = gpd.sjoin_nearest(pts.loc[miss, ['geometry']], polys[[key, 'geometry']],
                                 how='left', max_distance=NEAR_M)
        near = near[~near.index.duplicated(keep='first')]
        out.loc[near.index] = near[key].astype(object)
        how.loc[near.index[near[key].notna()]] = 'nearest'
    return out, how, multi


def tally(keys, pl):
    # sites and trees by key for the cbt-urban, voucher and other program groups
    f = pl.assign(key=keys.values).dropna(subset=['key'])
    res = {}
    for prog, (s, t) in PROGS.items():
        g = f[f.prog == prog].groupby('key')
        res[s] = g.size()
        res[t] = g.trees.sum()
    return pd.DataFrame(res).fillna(0)


def wmean(df, by, w, cols):
    # population-weighted means; a unit missing a value drops out of that mean only
    out = {}
    for name, col in cols.items():
        ok = df[col].notna() & df[w].notna()
        top = (df[col] * df[w]).where(ok).groupby(df[by]).sum()
        den = df[w].where(ok).groupby(df[by]).sum()
        out[name] = (top / den).where(den > 0)
    return pd.DataFrame(out)


def inside(points, polys):
    j = gpd.sjoin(points[['geometry']], polys[['geometry']], how='inner', predicate='intersects')
    return points.index.isin(j.index)


def parts(polys, m, red):
    """Share of each area on a map: through redlining only, redlining and another test, other tests only, and any."""
    m = gpd.GeoDataFrame({'red': np.asarray(red)}, geometry=m.geometry.make_valid().values, crs=m.crs)
    m = pd.concat([m[m.red].explode(), m[~m.red].explode()], ignore_index=True)
    left, right = m.sindex.query(polys.geometry, predicate='intersects')
    z = pd.DataFrame({'i': left, 'red': m.red.to_numpy()[right]})
    z['g'] = shapely.intersection(shapely.make_valid(polys.geometry.values[left]), m.geometry.values[right])
    out = np.zeros((len(polys), 4))
    for i, q in z.groupby('i'):
        r, o, a = (shapely.area(shapely.union_all(x.values, grid_size=.01)) for x in (q.g[q.red], q.g[~q.red], q.g))
        out[i] = a - o, r + o - a, a - r, a
    return pd.DataFrame(out, polys.index, ['only', 'both', 'other', 'any']).div(polys.geometry.area, axis=0).clip(0, 1)


def stand(pts, m, red):
    """The part of the map each planting stands on; within 30 m counts, for streets at an edge."""
    def hit(k, far):
        q = gpd.sjoin_nearest(pts, m.loc[k, ['geometry']], max_distance=30) if far else gpd.sjoin(pts, m.loc[k, ['geometry']], predicate='within')
        return pts.index.isin(q.index)
    r, o = hit(red, False), hit(~red, False)
    miss = ~(r | o)
    r, o = r | (miss & hit(red, True)), o | (miss & hit(~red, True))
    return pd.Series(np.select([r & ~o, r & o, o], ['only', 'both', 'other'], 'none'), pts.index)


def main():
    acs = pd.concat([read_acs('acs19_b19013.dat', ['B19013_E001']),
                     read_acs('acs19_b23025.dat', ['B23025_E003', 'B23025_E005']),
                     read_acs('acs19_b01003.dat', ['B01003_E001'])], axis=1)
    st = acs.loc['0400000US24']
    print(f'state median income {st.B19013_E001:,.0f}')
    print(f'state unemployment rate {100 * st.B23025_E005 / st.B23025_E003:.2f}%')

    tr = gpd.read_file(f'zip://{D}/tracts2019.zip')[['GEOID', 'geometry']].rename(columns={'GEOID': 'geoid'})
    tr['geoid'] = tr.geoid.astype(str)
    tr = tr.to_crs(CRS).reset_index(drop=True)
    assert tr.geoid.is_unique
    print(f'maryland 2010 tracts in file {len(tr)}')

    m21 = gpd.read_file(f'{D}/map2021.geojson').to_crs(CRS)
    m21['geoid'] = m21.AFFGEOID.astype(str).str[-11:]
    print(f'map2021 features {len(m21)}, distinct tracts {m21.geoid.nunique()}')
    # some tracts appear twice with different criteria text: keep the longest text (the union of
    # criteria in every case here) and mark redlined if any copy says Redlined
    m21['redl'] = m21.Qualifying.str.contains('Redlined')
    red_any = m21.groupby('geoid').redl.any()
    m21 = m21.assign(nq=m21.Qualifying.str.len()).sort_values(['geoid', 'nq'], ascending=[True, False])
    mp = m21.drop_duplicates('geoid').set_index('geoid')
    mp['redl'] = red_any.reindex(mp.index)
    print(f'map2021 tracts with a duplicate feature {int(m21.geoid.duplicated().sum())} extra rows; '
          f'longest-text redlined flag disagrees with any-copy flag in '
          f'{int((mp.Qualifying.str.contains("Redlined") != mp.redl).sum())} tracts')
    m24 = gpd.read_file(f'{D}/map2024.geojson').to_crs(CRS)
    m26 = gpd.read_file(f'{D}/map2026.geojson').to_crs(CRS)
    print(f'map2021 distinct tracts {len(mp)}, matched to tracts file {int(mp.index.isin(tr.geoid).sum())}')

    pl = pd.read_csv(f'{D}/plantings.csv')
    # some polygon records were entered twice, about a metre apart, with the same date and number of trees
    g = pl[pl.data_source.eq('Survey123 Polygon')]
    twin = [j for i, j in cKDTree(g[['x', 'y']]).query_pairs(1.5)
            if g.trees_planted.iloc[i] == g.trees_planted.iloc[j] and g.planting_date.iloc[i] == g.planting_date.iloc[j]]
    twin = g.index[sorted(set(twin))]
    print(f'polygon records entered twice and dropped {len(twin)}, trees {pl.trees_planted[twin].sum():,.0f}')
    pl = pl.drop(twin).reset_index(drop=True)
    pl['prog'] = np.select([pl.funding_program.eq('cbt-urban'), pl.funding_program.isin(VOUCHER)],
                           ['cbt', 'voucher'], default='other')
    pl['trees'] = pl.trees_planted.fillna(0.0)
    n0, t0 = len(pl), pl.trees.sum()
    print(f'plantings records {n0}, trees {t0:,.1f}; records with no tree count (read as 0): '
          f'{int(pl.trees_planted.isna().sum())}; programs: {pl.prog.value_counts().to_dict()}')
    pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(pl.x, pl.y), crs=CRS)
    cb = pl.prog.eq('cbt')

    # plantings to tracts
    ptr, how_t, multi_t = assign(pts, tr, 'geoid')
    kt = ptr.notna()
    print(f'tract join: in polygon {int((how_t == "in polygon").sum())}, nearest within {NEAR_M:.0f} m '
          f'{int((how_t == "nearest").sum())}, dropped {int((~kt).sum())} '
          f'(trees {pl.trees[~kt].sum():,.1f}, cbt-urban sites {int((~kt & cb).sum())}); '
          f'points on two tract edges {multi_t}')
    print(f'tract join totals sites {n0} -> {int(kt.sum())}, trees {t0:,.1f} -> {pl.trees[kt].sum():,.1f}')
    tt = tally(ptr, pl).reindex(tr.geoid).fillna(0)

    # block groups
    bg = gpd.read_file(f'zip://{T}/tes26/md.zip').to_crs(CRS).reset_index(drop=True)
    bg['geoid'] = bg.GEOID.astype(str)
    assert bg.geoid.is_unique
    miss_cols = list(TES_NUM.values()) + ['_tot1500', 'cbg_pop', 'land_area']
    bg[miss_cols] = bg[miss_cols].replace(MISSING, np.nan)
    bg['ua_ok'] = bg.ua_name.notna() & bg.ua_name.astype(str).str.strip().ne('')

    # land_area units: compare with polygon area in EPSG:5070 (m2 -> km2)
    bg['geom_km2'] = bg.geometry.area / 1e6
    ratio = (bg.land_area / bg.geom_km2)[bg.ua_ok].median()
    if 0.8 < ratio < 1.1:
        scale, unit = 1.0, 'km2'
    elif 0.3 < ratio < 0.5:
        scale, unit = SQMI_KM2, 'sq mi'
    else:
        raise SystemExit(f'land_area unit not identified, median ratio {ratio:.3f}')
    print(f'land_area is {unit} (median land_area / polygon km2 = {ratio:.3f})')
    bg['area_km2'] = bg.land_area * scale

    # interior points and tract membership
    rp = gpd.GeoDataFrame(geometry=bg.geometry.representative_point(), crs=CRS)
    j = gpd.sjoin(rp, tr, how='left', predicate='intersects')
    t10 = j[~j.index.duplicated(keep='first')].reindex(bg.index)['geoid']
    bg['tract10'] = t10.values
    print(f'block groups {len(bg)}; interior point in no 2010 tract: {int(bg.tract10.isna().sum())}')
    bg['on2024'] = inside(rp, m24).astype(int)
    bg['on2026'] = inside(rp, m26).astype(int)

    # public housing points
    h = pd.read_csv(f'{T}/hud_ph.csv').dropna(subset=['lon', 'lat']).reset_index(drop=True)
    hp = gpd.GeoDataFrame(geometry=gpd.points_from_xy(h.lon, h.lat), crs=4326).to_crs(CRS)
    hj = gpd.sjoin(hp, bg[['geoid', 'geometry']], how='inner', predicate='intersects')
    hud_ids = set(hj.geoid)
    bg['hud'] = bg.geoid.isin(hud_ids).astype(int)
    print(f'public housing points {len(hp)}, inside a block group {int(hp.index.isin(hj.index).sum())}, '
          f'block groups with a point {len(hud_ids)}')

    # plantings to block groups (all Maryland block groups)
    pbg, how_b, multi_b = assign(pts, bg, 'geoid')
    kb = pbg.notna()
    print(f'block group join: in polygon {int((how_b == "in polygon").sum())}, nearest within {NEAR_M:.0f} m '
          f'{int((how_b == "nearest").sum())}, dropped {int((~kb).sum())} '
          f'(trees {pl.trees[~kb].sum():,.1f}); points on two block-group edges {multi_b}')
    print(f'  dropped by program (records, trees): ' + '; '.join(
        f'{p} ({int((~kb & pl.prog.eq(p)).sum())}, {pl.trees[~kb & pl.prog.eq(p)].sum():,.1f})'
        for p in ['cbt', 'voucher', 'other']) + ' (the block-group file covers urban areas only)')
    print(f'block group join totals sites {n0} -> {int(kb.sum())}, trees {t0:,.1f} -> {pl.trees[kb].sum():,.1f}')
    tb = tally(pbg, pl).reindex(bg.geoid).fillna(0).set_axis(bg.index)

    bgk = bg.set_index('geoid')
    ua_of = pbg.map(bgk.ua_ok)
    pop_of = pbg.map(bgk.cbg_pop)
    kept = kb & ua_of.eq(True) & (pop_of > 0)
    nonurb = kb & ua_of.eq(False)
    zero = kb & ua_of.eq(True) & ~(pop_of > 0)
    print('cbt-urban records and trees by block-group outcome:')
    for label, m in [('kept in blockgroups.csv', kept), ('in non-urban block groups', nonurb),
                     ('in urban block groups with zero population', zero), ('in no block group within 500 m', ~kb)]:
        print(f'  {label}: sites {int((m & cb).sum())}, trees {pl.trees[m & cb].sum():,.1f}')
    print(f'  check: all cbt-urban sites {int(cb.sum())} = sum of the four groups '
          f'{int(((kept | nonurb | zero | ~kb) & cb).sum())}')

    # tracts
    use = bg[bg.ua_ok]
    pop_t = use.groupby('tract10').cbg_pop.sum()
    area_t = use.groupby('tract10').area_km2.sum()
    means = wmean(use, 'tract10', 'cbg_pop', TES_NUM)

    a = acs[acs.index.str.startswith('1400000US')].copy()
    a.index = a.index.str[9:]
    t = pd.DataFrame(index=tr.geoid)
    t.index.name = 'geoid'
    t['income'] = a.B19013_E001.reindex(t.index)
    t['unemp'] = (100 * a.B23025_E005 / a.B23025_E003).reindex(t.index)
    t['acspop'] = a.B01003_E001.reindex(t.index)
    t['on2021'] = t.index.isin(mp.index).astype(int)
    t['qualifying'] = mp.Qualifying.reindex(t.index)
    t['map_income'] = mp.Income.reindex(t.index)
    t['map_unemp'] = mp.Unemployment.reindex(t.index)
    t['redlined'] = mp.redl.reindex(t.index).fillna(False).astype(int)
    for c in tt.columns:
        t[c] = tt[c].reindex(t.index).fillna(0)
    t['pop'] = pop_t.reindex(t.index).fillna(0)
    t['area_km2'] = area_t.reindex(t.index).fillna(0)
    for c in TES_NUM:
        t[c] = means[c].reindex(t.index)
    for c in ['sites', 'vsites', 'osites']:
        t[c] = t[c].astype(int)
    t = t[['income', 'unemp', 'acspop', 'on2021', 'qualifying', 'map_income', 'map_unemp', 'redlined',
           'sites', 'trees', 'vsites', 'vtrees', 'osites', 'otrees', 'pop', 'area_km2',
           'canopy', 'goal', 'veg15', 'heat', 'lowinc', 'poc', 'tes']]

    print(f'tracts.csv: rows {len(t)}; cbt-urban sites {int(t.sites.sum())} of {int((kt & cb).sum())} assigned, '
          f'trees {t.trees.sum():,.1f} of {pl.trees[kt & cb].sum():,.1f} assigned')
    print(f'tracts.csv: voucher sites {int(t.vsites.sum())} of {int((kt & pl.prog.eq("voucher")).sum())}, '
          f'trees {t.vtrees.sum():,.1f} of {pl.trees[kt & pl.prog.eq("voucher")].sum():,.1f}; '
          f'other sites {int(t.osites.sum())} of {int((kt & pl.prog.eq("other")).sum())}; '
          f'population of block groups in tracts {t["pop"].sum():,.0f}')
    print(f'map2021 tracts matched by income in ACS: {int(t.income[t.on2021 == 1].notna().sum())} of '
          f'{int((t.on2021 == 1).sum())}')

    # checks of the map's own income and unemployment against ACS
    m = t.on2021 == 1
    both = m & t.income.notna() & t.map_income.notna()
    eq = (t.income[both] == t.map_income[both]).mean()
    d = (t.unemp - t.map_unemp).abs()[m & t.unemp.notna() & t.map_unemp.notna()]
    print(f'check income: map_income equals ACS income for share {eq:.4f} of {int(both.sum())} tracts')
    print(f'check unemp: max abs difference map_unemp vs ACS unemp {d.max():.4f} over {len(d)} tracts, '
          f'share within 0.05 {(d <= 0.05).mean():.4f}')

    # block-group table
    ret = bg[bg.ua_ok & (bg.cbg_pop > 0)]
    b = pd.DataFrame({
        'geoid': ret.geoid, 'county': ret.county, 'place': ret.place, 'ua': ret.ua_name,
        'pop': ret.cbg_pop, 'canopy': ret.treecanopy, 'goal': ret.tc_goal, 'source': ret.cnpysource,
        'veg15': ret._veg1500, 'tot15': ret._tot1500, 'heat': ret.temp_diff, 'lowinc': ret.pctpov,
        'poc': ret.pctpoc, 'tes': ret.tes, 'holc': ret.holc_grade, 'tract10': ret.tract10,
    }, index=ret.index)
    b['qualifying'] = ret.tract10.map(mp.Qualifying)
    # The redlining test makes only the graded land eligible, not its tract, so eligibility is a share of the area.
    # Plantings count as eligible where they stand (30 m allowed for streets at an edge).
    red = m21.Qualifying.str.contains('Redlined')
    # a shape with both kinds of test in its label counts for both
    both = m21[red & m21.Qualifying.ne('Redlined')]
    f21, fr = pd.concat([m21, both]).reset_index(drop=True), np.r_[red.to_numpy(), np.zeros(len(both), bool)]
    for k, v in parts(ret, f21, fr).items():
        b['e_' + k] = v
    for y, m in (('2024', m24), ('2026', m26)):
        b['e' + y] = parts(ret, m, np.zeros(len(m), bool))['any']
    rank_of = stand(pts, f21, pd.Series(fr))
    for k in ('other', 'both', 'only'):
        for pg, (cs, ct) in (('cbt', ('sites', 'trees')), ('voucher', ('vsites', 'vtrees')), ('any', ('asites', 'atrees'))):
            z = rank_of.eq(k) & (pl.prog.eq(pg) if pg != 'any' else True)
            q = pl.trees[z].groupby(pbg[z])
            b[f'{cs}_{k}'], b[f'{ct}_{k}'] = q.size().reindex(b.geoid).fillna(0).to_numpy(), q.sum().reindex(b.geoid).fillna(0).to_numpy()
    b['hud'] = ret.hud
    tbr = tb.loc[ret.index]
    for c in ['sites', 'trees', 'vsites', 'vtrees', 'osites', 'otrees']:
        b[c] = tbr[c]
    big = pl.prog.eq('cbt') & pl.data_source.eq('Survey123 Polygon')
    big &= rank_of.ne('none')
    b['ptrees'] = pl.trees[big].groupby(pbg[big]).sum().reindex(b.geoid).fillna(0).to_numpy()
    b['sites'] = b.sites.astype(int)
    b['vsites'] = b.vsites.astype(int)
    b['osites'] = b.osites.astype(int)

    print(f'blockgroups.csv: rows {len(b)} of {len(bg)} block groups; '
          f'retained cbt-urban sites {int(b.sites.sum())} (planting records in retained block groups '
          f'{int((kept & cb).sum())}), trees {b.trees.sum():,.1f} (of {pl.trees[kept & cb].sum():,.1f})')
    print(f'blockgroups.csv: retained voucher sites {int(b.vsites.sum())} (of {int((kept & pl.prog.eq("voucher")).sum())}), '
          f'other sites {int(b.osites.sum())} (of {int((kept & pl.prog.eq("other")).sum())}); '
          f'all retained records {int((b.sites + b.vsites + b.osites).sum())} vs {int(kept.sum())} in retained block groups')
    print('share of missing veg15 by county (blockgroups.csv):')
    vm = b.assign(miss=b.veg15.isna()).groupby('county').miss.agg(['mean', 'size'])
    print(vm.to_string(float_format=lambda x: f'{x:.3f}'))

    t.round(6).to_csv(f'{OUT}/tracts.csv')
    b.round(6).to_csv(f'{OUT}/blockgroups.csv', index=False)
    print('wrote md_program/tracts.csv and md_program/blockgroups.csv')


if __name__ == '__main__':
    main()
