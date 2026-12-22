"""Draw a grade-stratified random sample of points in Hartford and New Haven HOLC areas, fetch 80 m image
chips centred on each point (1934 mosaic and 2021 NAIP), and lay them out in shuffled contact sheets for
labelling. The sheets show only a sheet position; grade and city stay in points.csv."""
import io
import json
import os
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import shapely
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely.validation import make_valid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "aerial")
CITIES = ("Hartford", "New Haven")
PER_CELL = 38          # points per city x grade
HALF, PX = 40, 300     # chip half-width in metres, chip size in pixels
COLS, ROWS = 5, 4
LAYERS = {"1934": "Mosaic_1934_MAGIC", "2021": "NAIP_2021"}
URL = "https://cteco.uconn.edu/ctraster/rest/services/images/%s/ImageServer/exportImage?"


def areas():
    tr = Transformer.from_crs(4326, 32618, always_xy=True)
    parts = {}
    for f in json.load(open(os.path.join(ROOT, "data", "holc_crosswalk.geojson")))["features"]:
        p = f["properties"]
        if p["city"] in CITIES and p["state"] == "CT" and p["grade"] in ("A", "B", "C", "D"):
            parts.setdefault((p["city"], p["grade"], p["area_id"]), []).append(make_valid(shape(f["geometry"])))
    return {k: shapely.transform(unary_union(v), lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
            for k, v in parts.items()}


def fetch(args):
    layer, pid, x, y = args
    path = os.path.join(OUT, "chips", f"{layer}_{pid:03d}.png")
    if not os.path.exists(path):
        q = dict(bbox=f"{x-HALF},{y-HALF},{x+HALF},{y+HALF}", bboxSR=32618, imageSR=32618,
                 size=f"{PX},{PX}", format="png", interpolation="RSP_CubicConvolution", f="image")
        for attempt in range(4):
            try:
                raw = urllib.request.urlopen(URL % LAYERS[layer] + urllib.parse.urlencode(q), timeout=60).read()
                Image.open(io.BytesIO(raw)).convert("RGB").save(path)
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
    return path


if __name__ == "__main__":
    rng = np.random.default_rng(1934)
    rows = []
    A = areas()
    for city in CITIES:
        for g in "ABCD":
            u = unary_union([v for k, v in A.items() if k[0] == city and k[1] == g])
            x0, y0, x1, y1 = u.bounds
            got = 0
            while got < PER_CELL:
                x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
                if shapely.contains_xy(u, x, y):
                    aid = next(k[2] for k, v in A.items() if k[0] == city and k[1] == g and shapely.contains_xy(v, x, y))
                    rows.append((city, g, aid, x, y))
                    got += 1
    pts = pd.DataFrame(rows, columns=["city", "grade", "area_id", "x", "y"]).sample(frac=1, random_state=7).reset_index(drop=True)
    pts.insert(0, "pid", pts.index)
    pts.to_csv(os.path.join(OUT, "points.csv"), index=False)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch, [(l, r.pid, r.x, r.y) for l in LAYERS for r in pts.itertuples()]))
    n = COLS * ROWS
    for layer in LAYERS:
        for s in range(0, len(pts), n):
            W = Image.new("RGB", (COLS * (PX + 6), ROWS * (PX + 6)), "white")
            d = ImageDraw.Draw(W)
            for i, pid in enumerate(pts.pid[s:s + n]):
                im = Image.open(os.path.join(OUT, "chips", f"{layer}_{pid:03d}.png")).convert("RGB")
                if layer == "1934":     # stretch contrast chip by chip
                    a = np.asarray(im.convert("L"), float)
                    lo, hi = np.percentile(a, [1, 99])
                    im = Image.fromarray(np.clip((a - lo) / max(hi - lo, 1) * 255, 0, 255).astype("uint8")).convert("RGB")
                X, Y = i % COLS * (PX + 6), i // COLS * (PX + 6)
                W.paste(im, (X, Y))
                c = PX // 2
                for a, b in ((-22, -7), (7, 22)):
                    d.line((X + c + a, Y + c, X + c + b, Y + c), fill="red", width=2)
                    d.line((X + c, Y + c + a, X + c, Y + c + b), fill="red", width=2)
                d.rectangle((X, Y, X + 30, Y + 13), fill="yellow")
                d.text((X + 3, Y + 1), f"{pid:03d}", fill="black")
            W.save(os.path.join(OUT, "sheets", f"{layer}_{s // n:02d}.png"))
    print(pts.groupby(["city", "grade"]).agg(points=("pid", "size"), areas=("area_id", "nunique")))
