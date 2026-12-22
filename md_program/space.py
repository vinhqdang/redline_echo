"""Planting space listed by the State (parcels with at least an acre to plant, in eligible areas), summed by block group. Writes space.csv."""
import json
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd

from fetch import DNR, get

B = np.arange(0, 400000, 2000)


def part(a):
    d = get(f"{DNR}12/query", where=f"OBJECTID>{a} AND OBJECTID<={a + 2000}", outFields="OBJECTID,P_Area", outSR=5070, maxAllowableOffset=30, geometryPrecision=0, f="json")
    return [(x["attributes"]["OBJECTID"], x["attributes"]["P_Area"], *np.mean(x["geometry"]["rings"][0], axis=0)) for x in d["features"] if x.get("geometry") and x["geometry"]["rings"]]


n = get(f"{DNR}12/query", where="1=1", returnCountOnly="true", f="json")["count"]
with ThreadPoolExecutor(6) as ex:
    r = pd.DataFrame([z for p in ex.map(part, B) for z in p], columns=["id", "acres", "x", "y"])
p = gpd.GeoDataFrame(r, geometry=gpd.points_from_xy(r.x, r.y), crs=5070)
g = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["GEOID", "geometry"]].to_crs(5070)
j = gpd.sjoin(p, g, predicate="within").drop_duplicates("id")
print("pieces", len(r), "of", n, "| acres", round(r.acres.sum()), "| in urban block groups", round(j.acres.sum()))
j.groupby("GEOID").acres.agg(["size", "sum"]).rename(columns={"size": "pieces", "sum": "acres"}).rename_axis("geoid").to_csv("md_program/space.csv", float_format="%.3f")
