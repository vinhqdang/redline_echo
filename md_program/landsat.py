"""Median summer surface temperature 2018-2020 from Landsat 8 (Collection 2 Level 2), degrees C, by 2020 block group. Writes before2021.csv
together with NLCD tree canopy cover 2016 and 2019. Scenes come from the Planetary Computer; canopy from the MRLC coverage service."""
import warnings
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

R, CRS = 60, "EPSG:26985"
G = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["GEOID", "geometry"]].to_crs(CRS)
x0, y0, x1, y1 = G.total_bounds
W, H = int((x1 - x0) / R) + 1, int((y1 - y0) / R) + 1
TR = from_origin(x0, y1, R, R)
zone = rasterize(((g, i + 1) for i, g in enumerate(G.geometry)), (H, W), transform=TR, dtype="int32")
K = np.flatnonzero(zone)  # only pixels inside block groups are kept


def read(href, how):
    with rasterio.open(href) as s, WarpedVRT(s, crs=CRS, transform=TR, width=W, height=H, resampling=how) as v:
        return v.read(1).ravel()[K]


def scene(it):
    for k in range(3):
        try:
            a = pc.sign(it).assets
            st, qa = read(a["lwir11"].href, Resampling.nearest), read(a["qa_pixel"].href, Resampling.nearest)
            break
        except Exception as e:
            err = e
    else:
        print("failed", it.id, err)
        return None
    bad = (st == 0) | (qa == 1) | ((qa & 0b111111) != 0)  # fill, dilated cloud, cirrus, cloud, shadow, snow
    t = np.where(bad, np.nan, st * .00341802 + 149 - 273.15).astype("float32")
    print(it.id, round(float(np.isfinite(t).mean()), 2), flush=True)
    return np.where((t < 0) | (t > 75), np.nan, t)


if __name__ == "__main__":
    b = G.to_crs(4326).total_bounds
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    items = []
    for y in (2018, 2019, 2020):
        items += list(cat.search(collections=["landsat-c2-l2"], bbox=list(b), datetime=f"{y}-06-01/{y}-08-31", query={"platform": {"eq": "landsat-8"}, "eo:cloud_cover": {"lt": 60}, "landsat:collection_category": {"eq": "T1"}}).items())
    print(len(items), "scenes", flush=True)
    with ThreadPoolExecutor(8) as ex:
        X = [z for z in ex.map(scene, items) if z is not None]
    X = np.stack(X)
    k = zone > 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # pixels without a clear look stay empty
        v = np.concatenate([np.nanmedian(X[:, i:i + 200000], axis=0) for i in range(0, X.shape[1], 200000)])
    n = np.isfinite(X).sum(0)
    print("clear looks per pixel, 5/50/95%", np.percentile(n, [5, 50, 95]))
    d = pd.DataFrame({"z": zone[k], "lst": v, "looks": n}).groupby("z").agg(lst=("lst", "mean"), looks=("looks", "mean"))
    out = pd.DataFrame({"geoid": G.GEOID}, index=np.arange(1, len(G) + 1)).join(d)
    for y in (2016, 2019):
        with rasterio.open(f"data/md_program/tcc{y}.tif") as s:
            g5 = G.to_crs(s.crs)
            a = s.read(1)
            z = rasterize(((g, i + 1) for i, g in enumerate(g5.geometry)), a.shape, transform=s.transform, dtype="int32")
        ok = (z > 0) & (a <= 100)
        out[f"tcc{y}"] = pd.Series(a[ok].astype(float)).groupby(z[ok]).mean() / 100
    out.to_csv("md_program/before2021.csv", index=False, float_format="%.4f")
    print(out.describe().to_string())
