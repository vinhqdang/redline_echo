"""Download Maryland's public planting records and the official eligibility maps into data/md_program/. Read only.

Only records marked Public are requested. Fields about persons (email, notes, group, user names) are never requested, and the
records are used only as counts by census area."""
import json
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

OUT = "data/md_program/"
FMT = "https://mde.geodata.md.gov/mdedata/rest/services/FMT/FMT/FeatureServer/0/query"
DNR = "https://dnr.geodata.md.gov/dnrdata/rest/services/Forestry/5MT_TSNA/MapServer/"
FIELDS = "OBJECTID,trees_planted,tree_goal,planting_date,location_type,funding_program,data_accuracy,data_source,census_tract,JURSCODE,acres"


def get(u, tries=4, **k):
    for i in range(tries):
        try:
            r = urllib.request.Request(u + "?" + urllib.parse.urlencode(k), headers={"User-Agent": "python-client/1.0"})
            d = json.load(urllib.request.urlopen(r, timeout=60))
            if "error" not in d:
                return d
        except Exception as e:
            err = e
    raise RuntimeError(d if "d" in dir() else err)


def plantings():
    w = "QAQCStatus='Public'"
    ids = sorted(get(FMT, where=w, returnIdsOnly="true", f="json")["objectIds"])

    def part(i):
        d = get(FMT, where=f"{w} AND OBJECTID>={ids[i]} AND OBJECTID<={ids[min(i + 999, len(ids) - 1)]}", outFields=FIELDS, returnGeometry="false", returnCentroid="true", outSR=5070, f="json")
        return [{**x["attributes"], **{k: v for k, v in (x.get("centroid") or {}).items()}} for x in d["features"]]

    with ThreadPoolExecutor(4) as ex:
        r = pd.DataFrame([a for p in ex.map(part, range(0, len(ids), 1000)) for a in p])
    r.to_csv(OUT + "plantings.csv", index=False)
    print("plantings", len(r), "of", len(ids))


def layer(n, name):
    ids = sorted(get(f"{DNR}{n}/query", where="1=1", returnIdsOnly="true", f="json")["objectIds"])
    out = None
    for i in range(0, len(ids), 200):
        d = get(f"{DNR}{n}/query", objectIds=",".join(map(str, ids[i:i + 200])), outFields="*", outSR=4326, f="geojson", geometryPrecision=6)
        out = d if out is None else {**out, "features": out["features"] + d["features"]}
    json.dump(out, open(OUT + name + ".geojson", "w"))
    print(name, len(out["features"]), "of", len(ids))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(lambda f: f(), [plantings, lambda: layer(8, "map2021"), lambda: layer(9, "map2024"), lambda: layer(3, "map2026"), lambda: layer(5, "holc")]))
