"""Download Los Angeles precinct boundaries (Registrar map layers) and merge the five district maps.

A precinct on a district line appears in two maps, often as a sliver in one of them, so all parts are dissolved
by precinct code. Writes data/la_votes/la2016.gpkg and la2018.gpkg. Run from the repo root before build.py.
"""
import json
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import pandas as pd

BASE = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/"
LAYERS = {
    "2016": ["2016_General_Web_Map_Layout_1stSupervisorial_WFL1", "2016_General_Web_Map_Layout__2nd_Supervisorial_WFL1",
             "2016_General_Web_Map_Layout_WFL1", "2016_General_Web_Map_Layout_4thSupervisorial__WFL1",
             "2016_General_Web_Map_Layout_5thSupervisorial_WFL1"],
    "2018": ["2018_General_Web_Map_Layout_1stSupervisorial_WFL1", "2018_General_Web_Map_Layout__2nd_Supervisorial_WFL1",
             "2018_General_Web_Layout_WFL1", "2018_General_Web_Map_Layout_4thSupervisorial__WFL1",
             "2018_General_Web_Map_Layout_5thSupervisorial_WFL1"],
}
STEP = 500


def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": "python-client/1.0"})
    return json.loads(urllib.request.urlopen(r, timeout=40).read())


def layer(service):
    root = BASE + service + "/FeatureServer"
    lid = next(x["id"] for x in get(root + "?f=json")["layers"] if "General Election" in x["name"])
    q = f"{root}/{lid}/query?"
    n = get(q + "where=1%3D1&returnCountOnly=true&f=json")["count"]

    def page(o):
        return get(q + urllib.parse.urlencode(dict(where="1=1", outFields="Cnsld", outSR=4326, resultOffset=o,
                                                   resultRecordCount=STEP, f="geojson")))["features"]
    with ThreadPoolExecutor(4) as ex:
        feats = [f for p in ex.map(page, range(0, n, STEP)) for f in p]
    assert len(feats) == n, service
    return gpd.GeoDataFrame.from_features(feats, crs=4326)


if __name__ == "__main__":
    os.makedirs("data/la_votes", exist_ok=True)
    for year, services in LAYERS.items():
        g = pd.concat([layer(s) for s in services], ignore_index=True).to_crs(26911)
        g["geometry"] = g.geometry.make_valid()
        d = g.dissolve(by="Cnsld", as_index=False)[["Cnsld", "geometry"]]
        print(year, "parts", len(g), "precincts", len(d), "km2", round(d.area.sum() / 1e6))
        path = f"data/la_votes/la{year}.gpkg"
        if os.path.exists(path):
            os.remove(path)
        d.to_crs(4326).to_file(path)
