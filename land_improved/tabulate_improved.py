import json,re,numpy as np,pandas as pd
def num(x):
    n=[float(v) for v in re.findall(r"\d+(?:\.\d+)?",str(x or ""))]; n=[v for v in n if v<=100]
    return np.mean(n[:2]) if n and re.search(r"[-–]|to",str(x)) else (n[0] if n else np.nan)
rows=[];forms=0
for k,y,f,d in json.load(open("data/holc_forms/ads_all.json")):
    if not isinstance(d,dict): continue
    for lab,v in d.items():
        a=v.get("areaDesc") if isinstance(v,dict) else None
        if not isinstance(a,dict): continue
        s1,s3=a.get("1"),a.get("3"); forms+=1
        if not(isinstance(s1,dict) and isinstance(s3,dict) and isinstance(s1.get("d"),str) and isinstance(s3.get("c"),dict)): continue
        g=re.search(r"[ABCD]",lab); 
        if not g: continue
        rows.append((k[0],k[1],y,lab,g[0],s1["d"],num(s1["d"]),num(s3["c"].get("1")),num((s3.get("g") or {}).get("1") if isinstance(s3.get("g"),dict) else None)))
D=pd.DataFrame(rows,columns="state city year label grade raw improved age new".split()); D.to_csv("land_improved/improved.csv",index=False)
print("forms",forms,"1937-type",len(D),"cities",D.groupby(["state","city"]).ngroups); V=D.dropna(subset=["improved"]); print("numeric",len(V),"cities",V.groupby(["state","city"]).ngroups)
print("nonnumeric raw",D[D.improved.isna()].raw.value_counts().head(8).to_dict()); print(D.sample(12,random_state=1)[["city","label","raw","improved","age","new"]])
print(V.groupby("grade").improved.describe().round(1)); print(V.assign(lt50=V.improved<50,lt25=V.improved<25).groupby("grade")[["lt50","lt25"]].agg(["sum","mean"]).round(2))
w=V.improved-V.groupby(["state","city"]).improved.transform("mean"); print("within-city mean dev",w.groupby(V.grade).mean().round(1).to_dict())
tot=((V.improved-V.improved.mean())**2).sum(); fe=(V.groupby(["state","city"]).improved.transform("mean")); r=w-w.groupby(V.grade).transform("mean"); print("share within-city variance explained by grade",1-(r**2).sum()/(w**2).sum())
c=V.groupby(["state","city","grade"]).improved.mean().unstack(); q=(c.D-c.A).dropna(); print("cities D-A>0",(q>0).sum(),len(q)); print(V[V.state.isin(["CT"])].groupby(["city","grade"]).improved.mean().unstack().round(0))
