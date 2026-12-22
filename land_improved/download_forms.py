"""Download HOLC area description forms (Mapping Inequality) to data/holc_forms/ads_all.json. Run from repo root; needs mi.json there."""
import json,re,csv,urllib.request,time
from concurrent.futures import ThreadPoolExecutor
B="https://dsl.richmond.edu/panorama/redlining/static/citiesData/"
seen={}
for f in json.load(open("data/holc_forms/mi.json"))["features"]:
    p=f["properties"]; seen.setdefault((p["state"],p["city"]),{})[p["area_id"]]=(p["label"],p["grade"])
Y={(r[2],r[1]):r[3] for r in csv.reader(open("land_improved/map_years.csv"))}
def get(k):
    n=k[0]+re.sub(r"[^A-Za-z.\-]","",k[1])
    for y in dict.fromkeys([Y.get(k,""),"19XX","1937","1938","1939",""]):
        for f in ("areadescriptions",):
            try:
                b=urllib.request.urlopen(urllib.request.Request(B+n+y+"/"+f+".json",headers={"User-Agent":"python-client/1.0"}),timeout=15).read()
                if b[:1] in b"[{": return k,y,f,json.loads(b)
            except Exception: pass
    return k,None,None,None
with ThreadPoolExecutor(8) as ex: R=list(ex.map(get,[k for k in seen]))
print(len(R),sum(d is not None for *_,d in R),[k for k,y,f,d in R if d is None])
json.dump([[k,y,f,d] for k,y,f,d in R],open("data/holc_forms/ads_all.json","w"))
