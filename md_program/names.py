"""Neighborhoods of Baltimore on land that only redlining made eligible, by residents (spread evenly over block groups). Writes names.csv."""
import geopandas as gpd

URL = ("https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/neighborhood_boundaries/FeatureServer/0/query"
       "?where=1%3D1&outFields=Name&outSR=26985&f=geojson")
n = gpd.read_file(URL).set_crs(26985, allow_override=True)
a = gpd.read_file("data/md_program/map2021.geojson").to_crs(26985)
a["geometry"] = a.make_valid()
a = a[a.Qualifying == "Redlined"].dissolve()[["geometry"]]
g = gpd.read_file("zip://data/tree_law/tes26/md.zip")[["cbg_pop", "geometry"]].to_crs(26985)
g["area"] = g.area
i = gpd.overlay(gpd.overlay(g, a), n)
i["residents"] = i.cbg_pop * i.area / i["area"]
i.groupby("Name").residents.sum().sort_values(ascending=False).round().astype(int).to_csv("md_program/names.csv")
