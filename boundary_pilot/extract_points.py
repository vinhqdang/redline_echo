"""Pilot: per-point LST, NDVI and NDVI degraded to 90 m (3x3 block mean, cubic back to 30 m)."""
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=os.path.join(ROOT,"data","pilot")
import json,sys,os,time,warnings; warnings.filterwarnings("ignore")
import numpy as np,pandas as pd
from multiprocessing import Pool
HOLC=os.path.join(ROOT,"data","holc_crosswalk.geojson"); os.makedirs(S,exist_ok=True); STEP,MAXD=60,1000
PAIRS={"AB":"AB","BC":"BC","CD":"CD"}
CITIES=[("Los Angeles","CA"),("Chicago","IL"),("Detroit","MI"),("Cleveland","OH"),("St. Louis","MO"),("Indianapolis","IN"),("Pittsburgh","PA"),("Essex Co.","NJ"),("Greater Kansas City","MO"),("Akron","OH")]
def nblur(a,f):
    m=np.isfinite(a); n=f(np.where(m,a,0.)); w=f(m.astype(float))
    return np.where(m&(w>.5),n/np.maximum(w,1e-6),np.nan)
def degrade(a):
    from scipy.ndimage import zoom
    h,w=(a.shape[0]//3)*3,(a.shape[1]//3)*3; out=np.full(a.shape,np.nan); b=a[:h,:w]
    with np.errstate(all="ignore"): c=np.nanmean(b.reshape(h//3,3,w//3,3).transpose(0,2,1,3).reshape(h//3,w//3,9),axis=2)
    bad=~np.isfinite(c); c2=np.where(bad,np.nanmean(c),c)
    up=zoom(c2,3,order=3,mode="nearest",grid_mode=True)
    ub=np.kron(bad,np.ones((3,3)))>0; up[ub]=np.nan; out[:h,:w]=up; return np.where(np.isfinite(a),out,np.nan)
def run(cs):
    import shapely,rasterio,pystac_client,planetary_computer as pc
    sys.path.insert(0,ROOT); from rd_lst_boundary import polygonal
    from pyproj import Transformer; from rasterio.windows import from_bounds; from scipy.ndimage import gaussian_filter
    from shapely.geometry import shape; from shapely.ops import unary_union; from shapely.validation import make_valid
    city,st=cs; t0=time.time(); P={}
    for f in json.load(open(HOLC))["features"]:
        p=f["properties"]
        if p["city"]==city and p["state"]==st and p.get("grade") in ("A","B","C","D"): P.setdefault((p["area_id"],p["grade"]),[]).append(make_valid(shape(f["geometry"])))
    A=[(g,polygonal(unary_union(v))) for (_,g),v in P.items()]; A=[a for a in A if not a[1].is_empty]
    lon,lat=unary_union([a for _,a in A]).centroid.coords[0]; crs=f"EPSG:{32600+int((lon+180)//6)+1}"
    T=Transformer.from_crs("EPSG:4326",crs,always_xy=True)
    A=[(g,shapely.transform(a,lambda c:np.column_stack(T.transform(c[:,0],c[:,1])))) for g,a in A]
    gu={g:polygonal(unary_union([make_valid(a) for q,a in A if q==g])) for g in "ABCD"}
    ext=unary_union(list(gu.values())).bounds
    gx,gy=np.meshgrid(np.arange(ext[0],ext[2],STEP),np.arange(ext[1],ext[3],STEP)); X,Y=gx.ravel(),gy.ravel()
    gr=np.full(len(X),"",object)
    for g in "ABCD": shapely.prepare(gu[g]); gr[shapely.contains_xy(gu[g],X,Y)]=g
    k=gr!=""; pts=pd.DataFrame(dict(x=X[k],y=Y[k],grade=gr[k])); fr=[]
    for n,(b,w) in PAIRS.items():
        seg=gu[b].boundary.intersection(gu[b].buffer(10).intersection(gu[w].buffer(10)))
        if seg.is_empty: continue
        s=pts[pts.grade.isin([b,w])].copy(); d=shapely.distance(shapely.points(s.x.values,s.y.values),seg)
        s["dist"]=np.where(s.grade==w,d,-d); s["pair"]=n; fr.append(s[d<=MAXD])
    rd=pd.concat(fr); u=rd[["x","y"]].drop_duplicates().reset_index(drop=True)
    bb=Transformer.from_crs(crs,"EPSG:4326",always_xy=True).transform_bounds(*ext)
    cat=pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
    it=[i for i in cat.search(collections=["landsat-c2-l2"],bbox=bb,datetime="2019-06-01/2022-08-31",query={"eo:cloud_cover":{"lt":15},"platform":{"in":["landsat-8","landsat-9"]}}).items() if i.properties["datetime"][5:7] in("06","07","08")]
    tiles={}
    for i in it: tiles.setdefault((i.properties["landsat:wrs_path"],i.properties["landsat:wrs_row"]),[]).append(i)
    V={v:np.full(len(u),np.nan) for v in("lst","ndvi","ndvi90","ndvi_g60")}; ns=0
    for grp in tiles.values():
        acc={v:[] for v in V}
        for i in sorted(grp,key=lambda i:i.properties["eo:cloud_cover"])[:3]:
            R={}
            for b in("red","nir08","lwir11","qa_pixel"):
                for a in range(4):
                    try:
                        with rasterio.open(i.assets[b].href) as ds:
                            tx=Transformer.from_crs(crs,ds.crs,always_xy=True); e=tx.transform_bounds(ext[0]-2000,ext[1]-2000,ext[2]+2000,ext[3]+2000)
                            win=from_bounds(*e,ds.transform).round_offsets().round_lengths().intersection(rasterio.windows.Window(0,0,ds.width,ds.height))
                            R[b]=ds.read(1,window=win).astype(float); tr=ds.window_transform(win); break
                    except rasterio.errors.WindowError: break
                    except Exception:
                        if a==3: raise
                        time.sleep(2**a)
                if b not in R: break
            if len(R)<4: continue
            q=R["qa_pixel"].astype(int); bad=(q&0b11111)>0
            red=np.where((R["red"]==0)|bad,np.nan,R["red"]*2.75e-5-.2); nir=np.where((R["nir08"]==0)|bad,np.nan,R["nir08"]*2.75e-5-.2)
            nd=(nir-red)/(nir+red); nd[~((nd>-1)&(nd<1))]=np.nan
            L=np.where((R["lwir11"]==0)|bad,np.nan,R["lwir11"]*.00341802+149-273.15); L[~((L>5)&(L<70))]=np.nan
            im=dict(lst=L,ndvi=nd,ndvi90=degrade(nd),ndvi_g60=nblur(nd,lambda z:gaussian_filter(z,2.)))
            px,py=tx.transform(u.x.values,u.y.values); c=np.floor((px-tr.c)/tr.a).astype(int); r=np.floor((py-tr.f)/tr.e).astype(int)
            ok=(r>=0)&(c>=0)&(r<nd.shape[0])&(c<nd.shape[1]); ns+=1
            for v in V: z=np.full(len(u),np.nan); z[ok]=im[v][r[ok],c[ok]]; acc[v].append(z)
        for v in V:
            if acc[v]: V[v]=np.where(np.isnan(V[v]),np.nanmean(np.vstack(acc[v]),0),V[v])
    for v in V:u[v]=V[v]
    rd=rd.merge(u,on=["x","y"]).dropna(); rd["city"]=city; rd.to_csv(f"{S}/pts_{city.replace(' ','_')}.csv",index=False)
    return f"{city}: {len(rd):,} pts, {ns} scenes, {time.time()-t0:.0f}s"
if __name__=="__main__":
    with Pool(4) as p:
        rs=[(c,p.apply_async(run,(c,))) for c in CITIES]
        for c,r in rs:
            try: print(r.get(),flush=True)
            except Exception as e: print(c,"FAIL",type(e).__name__,str(e)[:200],flush=True)
