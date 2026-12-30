"""Residents by 2020 census block, in place of shares of area: part of each block group's residents on each kind of eligible land, and the 2010 tract
in which most of its residents live. A block's residents are spread over its own land. Follows PLAN_revision.md, part E. Writes blocks.csv."""
import geopandas as gpd
import numpy as np
import pandas as pd

from build import CRS, parts

b = gpd.read_file("zip://data/md_program/blocks20.zip", columns=["GEOID20", "POP20", "ALAND20", "UR20"])
d = pd.read_csv("md_program/blockgroups.csv", dtype={"geoid": str, "tract10": str})
b["bg"] = b.GEOID20.str[:12]
b = b[b.bg.isin(d.geoid) & (b.POP20 > 0) & (b.UR20 == "U")].to_crs(CRS).reset_index(drop=True)
m = gpd.read_file("data/md_program/map2021.geojson").to_crs(CRS)
red = m.Qualifying.str.contains("Redlined")
both = m[red & m.Qualifying.ne("Redlined")]
f, fr = pd.concat([m, both]).reset_index(drop=True), np.r_[red.to_numpy(), np.zeros(len(both), bool)]
s = parts(b, f, fr)
t = gpd.read_file("zip://data/md_program/tracts2019.zip")[["GEOID", "geometry"]].to_crs(CRS)
j = gpd.sjoin(gpd.GeoDataFrame(geometry=b.representative_point(), crs=CRS), t, predicate="within", how="left")
b["tract10"] = j[~j.index.duplicated()].GEOID
out = s.mul(b.POP20, axis=0).groupby(b.bg).sum().div(b.groupby("bg").POP20.sum(), axis=0).add_prefix("p_")
x = b.groupby(["bg", "tract10"]).POP20.sum().reset_index().sort_values("POP20")
out["tract10_pop"], out["blocks_pop"] = x.groupby("bg").tract10.last(), b.groupby("bg").POP20.sum()
out["share_in_tract"] = x.groupby("bg").POP20.last() / x.groupby("bg").POP20.sum()
out.rename_axis("geoid").to_csv("md_program/blocks.csv", float_format="%.5f")
d = d.set_index("geoid").join(out)
print(len(out), "of", len(d), "| blocks", len(b))
print("residents in blocks against Tree Equity Score, ratio", round(d.blocks_pop.sum() / d["pop"].sum(), 3), "| block groups given another tract", int((d.tract10 != d.tract10_pop).sum()), "| residents in the tract with most", round(np.average(d.share_in_tract.fillna(1), weights=d["pop"]), 4))
for k in ("only", "both", "other", "any"):
    P, e, p = d["pop"], d["e_" + k], d["p_" + k].fillna(d["e_" + k])
    print(f"{k:6} by area {(P*e).sum()/1e3:8.1f}  by blocks {(P*p).sum()/1e3:8.1f} thousand | low-income {100*(P*e*d.lowinc).sum()/(P*e).sum():.1f} {100*(P*p*d.lowinc).sum()/(P*p).sum():.1f}")
