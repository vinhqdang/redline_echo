"""Add summer Landsat 8/9 surface temperature gaps (clear pixels, up to 4 scenes per city) on the NLCD grid."""
import glob
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import planetary_computer as pc
import pystac_client
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2")


def one(path):
    out = path.replace("_canopy.tif", "_lst.tif")
    if os.path.exists(out):
        return out, "cached"
    try:
        with rasterio.open(path) as d:
            tr, w, h, b, prof = d.transform, d.width, d.height, d.bounds, d.profile
        bb = Transformer.from_crs(5070, 4326, always_xy=True).transform_bounds(*b)
        cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
        it = [i for y in range(2019, 2023) for i in cat.search(
            collections=["landsat-c2-l2"], bbox=bb, datetime=f"{y}-06-01/{y}-08-31",
            query={"eo:cloud_cover": {"lt": 20}, "platform": {"in": ["landsat-8", "landsat-9"]}}).items()]
        from shapely.geometry import box, shape
        cover = lambda i: shape(i.geometry).intersection(box(*bb)).area / box(*bb).area
        it = sorted([i for i in it if cover(i) > .97], key=lambda i: i.properties["eo:cloud_cover"])
        layers = []
        for i in it:
            if len(layers) == 4:
                break
            v = {}
            try:
                for k in ("lwir11", "qa_pixel"):
                    with rasterio.open(i.assets[k].href) as s, WarpedVRT(
                            s, crs="EPSG:5070", transform=tr, width=w, height=h,
                            resampling=Resampling.nearest) as r:
                        v[k] = r.read(1)
            except rasterio.errors.RasterioIOError as e:
                print("skipped scene", i.id, str(e)[-90:])
                continue
            t = np.where((v["lwir11"] > 0) & ((v["qa_pixel"] >> 6) & 1 == 1), v["lwir11"] * 0.00341802 + 149 - 273.15, np.nan)
            layers.append(t - np.nanmean(t))
        a = np.nanmean(np.stack(layers), axis=0).astype("float32")
        prof.update(dtype="float32", nodata=np.nan)
        with rasterio.open(out, "w", **prof) as d:
            d.write(a, 1)
        return out, len(layers)
    except Exception as e:
        return out, f"FAILED {type(e).__name__} {str(e)[:80]}"


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as ex:
        for o, n in ex.map(one, sorted(glob.glob("data/nlcd/*_canopy.tif"))):
            print(os.path.basename(o), n, flush=True)
