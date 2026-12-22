"""Assign every pilot point to its nearest ~100 m boundary piece, that piece's border (pair of HOLC areas) and its road class."""
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=os.path.join(ROOT,"data","pilot")
import sys,json,time,os,urllib.parse,urllib.request,warnings; warnings.filterwarnings("ignore")
import numpy as np,pandas as pd,shapely; from multiprocessing import Pool
sys.path[:0]=[ROOT]
from extract_points import CITIES,HOLC; from rd_lst_boundary import polygonal
from pyproj import Transformer; from shapely.geometry import shape,LineString; from shapely.ops import unary_union,linemerge; from shapely.validation import make_valid
def get(u):
    for a in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=60))
        except Exception:
            if a==3: raise
            time.sleep(2**a)
def hpms(st,bb):
    U=f"https://geo.dot.gov/server/rest/services/Hosted/HPMS_FULL_{st}_2022/FeatureServer/0/query?"; out=[]; off=0
    while True:
        q=dict(where="f_system<=5",geometry=",".join(map(str,bb)),geometryType="esriGeometryEnvelope",inSR=4326,outSR=4326,spatialRel="esriSpatialRelIntersects",outFields="f_system",returnGeometry="true",f="json",resultOffset=off,resultRecordCount=2000,orderByFields="objectid",geometryPrecision=6)
        r=get(U+urllib.parse.urlencode(q))
        if "error" in r: raise RuntimeError(f"{st} {r['error']}")
        out+=r["features"]; off+=len(r["features"])
        if not r.get("exceededTransferLimit") or not r["features"]: return out
def run(cs):
    city,st=cs; t0=time.time(); P={}
    for f in json.load(open(HOLC))["features"]:
        p=f["properties"]
        if p["city"]==city and p["state"]==st and p.get("grade") in("A","B","C","D"): P.setdefault((p["area_id"],p["grade"]),[]).append(make_valid(shape(f["geometry"])))
    A=[(i,g,polygonal(unary_union(v))) for (i,g),v in P.items()]; A=[a for a in A if not a[2].is_empty]
    al=unary_union([a[2] for a in A]); lon,lat=al.centroid.coords[0]; bb=al.bounds; T=Transformer.from_crs("EPSG:4326",f"EPSG:{32600+int((lon+180)//6)+1}",always_xy=True)
    pj=lambda g:shapely.transform(g,lambda c:np.column_stack(T.transform(c[:,0],c[:,1])))
    A=[(i,g,make_valid(pj(a))) for i,g,a in A]
    fe=[]
    cf=f"{S}/hpms_{city.replace(' ','_')}.json"
    if os.path.exists(cf): fe=json.load(open(cf))
    else:
        for s in [st]+(["KS"] if "Kansas" in city else []): fe+=hpms(s,bb)
        json.dump(fe,open(cf,"w"))
    R={c:[] for c in range(1,6)}
    for f in fe:
        for p in f.get("geometry",{}).get("paths",[]):
            if len(p)>1: R[int(f["attributes"]["f_system"])].append(pj(LineString([q[:2] for q in p])))
    tree={k:shapely.STRtree([l for c in cl for l in R[c]]) for k,cl in dict(art=(1,2,3,4),art34=(3,4),coll=(5,)).items()}
    geoms=[a[2] for a in A]; tr=shapely.STRtree(geoms); pcs=[]
    for i,(ai,g,a) in enumerate(A):
        if g=="D": continue
        w=chr(ord(g)+1); ab=a.buffer(10)
        for j in tr.query(ab):
            if A[j][1]!=w: continue
            seg=a.boundary.intersection(ab.intersection(A[j][2].buffer(10)))
            ls=[l for l in shapely.get_parts(seg) if l.geom_type=="LineString"]
            if not ls: continue
            m=linemerge(ls) if len(ls)>1 else ls[0]
            for l in shapely.get_parts(m):
                if l.length<5: continue
                n=max(1,round(l.length/100))
                for k in range(n): pcs.append((g+w,f"{ai}|{A[j][0]}",shapely.ops.substring(l,k/n,(k+1)/n,normalized=True)))
    pc=pd.DataFrame(pcs,columns=["pair","border","g"]); pc["len"]=shapely.length(pc.g.values); pc=pc[pc.len>0].reset_index(drop=True)
    fr=np.linspace(.05,.95,9); q=np.array([shapely.line_interpolate_point(pc.g.values,f,normalized=True) for f in fr])
    for k,t in tree.items():
        d=np.full(q.shape,1e4)
        for r in range(len(fr)):
            (a,b),z=t.query_nearest(q[r],return_distance=True,all_matches=False); d[r,a]=z
        for tol in(25,40,60): pc[f"{k}{tol}"]=(d<=tol).mean(0)
    pt=pd.read_csv(f"{S}/pts_{city.replace(' ','_')}.csv"); pt["piece"]=-1
    for pr in pt.pair.unique():
        s=pc.index[pc.pair==pr]; m=(pt.pair==pr).values; t=shapely.STRtree(pc.g.values[s]); (a,b),z=t.query_nearest(shapely.points(pt.x.values[m],pt.y.values[m]),return_distance=True,all_matches=False)
        pt.loc[m,"piece"]=s.values[b]; err=np.abs(z-abs(pt.dist.values[m]))
    pt=pt.join(pc.drop(columns=["g","pair"]),on="piece"); pt.to_pickle(f"{S}/rp_{city.replace(' ','_')}.pkl")
    L=pc.len; return f"{city}: {len(fe)} road feats, {len(pc)} pieces {L.sum()/1e3:.0f} km, arterial {100*(L*(pc.art40>=2/3)).sum()/L.sum():.0f}%, no arterial/collector {100*(L*((pc.art40==0)&(pc.coll40==0))).sum()/L.sum():.0f}%, dist mismatch>1m {100*(err>1).mean():.1f}%, {time.time()-t0:.0f}s"
if __name__=="__main__":
    with Pool(4) as p:
        for c,r in [(c,p.apply_async(run,(c,))) for c in CITIES]:
            try: print(r.get(),flush=True)
            except Exception as e: print(c,"FAIL",type(e).__name__,str(e)[:300],flush=True); import traceback; traceback.print_exc()
