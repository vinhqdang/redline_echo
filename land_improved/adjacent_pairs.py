import json,re,pandas as pd,numpy as np
from shapely.geometry import shape; from shapely.validation import make_valid; from shapely.strtree import STRtree
D=pd.read_csv("land_improved/improved.csv"); nyc=["Queens","Brooklyn","Staten Island","Bronx","Manhattan"]; D=D[~D.city.isin(nyc)]
multi=D.raw.astype(str).str.contains(r"res|;|,",case=False); print("dropped multi-number",multi.sum()); V=D[~multi].dropna(subset=["improved"]).copy()
print(len(V),V.groupby(["state","city"]).ngroups); print(V.groupby("grade").improved.agg(["count","mean","median"]).round(1))
for t in(25,50): print("<",t,V.assign(x=V.improved<t).groupby("grade").x.agg(["sum","mean"]).round(2).to_dict())
W=V.improved-V.groupby(["state","city"]).improved.transform("mean"); print("within city",W.groupby(V.grade).mean().round(1).to_dict())
G={}
for f in json.load(open("data/holc_forms/mi.json"))["features"]:
    p=f["properties"]; G[(p["state"],p["city"],str(p["label"]).strip())]=make_valid(shape(f["geometry"]))
V["geom"]=[G.get((r.state,r.city,r.label)) for r in V.itertuples()]; print("matched",V.geom.notna().mean().round(3)); V=V[V.geom.notna()]
out=[]
for k,g in V.groupby(["state","city"]):
    g=g.reset_index(drop=True); t=STRtree(list(g.geom))
    for i,r in g.iterrows():
        for j in t.query(r.geom.buffer(.0005)):
            if j>i and g.grade[j]!=r.grade and r.geom.distance(g.geom[j])<.0005: out.append((*k,*sorted([(r.grade,r.label,r.improved),(g.grade[j],g.label[j],g.improved[j])])))
P=pd.DataFrame([(s,c,a[0]+b[0],a[1],b[1],a[2],b[2]) for s,c,a,b in out],columns="state city pair hi lo imp_hi imp_lo".split())
print("adjacent pairs",P.pair.value_counts().to_dict())
for t in(50,60): q=P[(P.imp_hi<=t)&(P.imp_lo<=t)]; print("both <=",t,q.pair.value_counts().to_dict(),"cities",q.groupby(["state","city"]).ngroups)
P.to_csv("land_improved/pairs.csv",index=False)
y=pd.read_csv("land_improved/map_years.csv",header=None)
print(y[3].value_counts().to_dict())
