"""Milwaukee County 1937: 25 points per HOLC grade, two shuffled sets of labelling sheets. Run from the repo root."""
import os,io,json,time,urllib.request,urllib.parse,numpy as np,pandas as pd,shapely
from concurrent.futures import ThreadPoolExecutor; from PIL import Image,ImageDraw
from shapely.geometry import shape; from shapely.ops import unary_union; from shapely.validation import make_valid; from pyproj import Transformer
O="data/mke"; os.makedirs(O+"/c",exist_ok=True); T=Transformer.from_crs(4326,32616,always_xy=True); P={}
for f in json.load(open("data/holc_crosswalk.geojson"))["features"]:
    p=f["properties"]
    if p["city"]=="Milwaukee Co." and p["grade"] in tuple("ABCD"): P.setdefault((p["grade"],p["area_id"]),[]).append(make_valid(shape(f["geometry"])))
A={k:shapely.transform(unary_union(v),lambda c:np.column_stack(T.transform(c[:,0],c[:,1]))) for k,v in P.items()}; rng=np.random.default_rng(1937); R=[]
for g in "ABCD":
    u=unary_union([v for k,v in A.items() if k[0]==g]); b=u.bounds; n=0
    while n<25:
        x,y=rng.uniform(b[0],b[2]),rng.uniform(b[1],b[3])
        if shapely.contains_xy(u,x,y): R.append((g,next(k[1] for k,v in A.items() if k[0]==g and shapely.contains_xy(v,x,y)),x,y)); n+=1
p=pd.DataFrame(R,columns=["grade","area_id","x","y"]).sample(frac=1,random_state=3).reset_index(drop=True); p.to_csv(O+"/points.csv",index_label="pid")
def get(a):
    i,x,y,h,yr=a; q=dict(bbox=f"{x-h},{y-h},{x+h},{y+h}",bboxSR=32616,imageSR=32616,size="300,300",format="png",interpolation="RSP_CubicConvolution",f="image")
    for t in range(4):
        try: return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f"https://lio.milwaukeecountywi.gov/imagery/rest/services/aerial/aerial_{yr}/ImageServer/exportImage?"+urllib.parse.urlencode(q),headers={"User-Agent":"python-imagery-client/1.0"}),timeout=40).read())).convert("L")
        except Exception:
            if t==3: raise
            time.sleep(2**t)
key=p.index.to_series().sample(frac=1,random_state=5).tolist(); json.dump(key,open(O+"/key.json","w"))
for nm,o,h,yr in(("A",list(range(100)),50,1937),("B",key,65,1937)):
    with ThreadPoolExecutor(4) as ex: im=list(ex.map(get,[(i,p.x[i],p.y[i],h,yr) for i in o]))
    for s in range(len(o)//20):
        W=Image.new("RGB",(1530,1224),"white"); d=ImageDraw.Draw(W)
        for j in range(20):
            a=np.asarray(im[s*20+j],float); lo,hi=np.percentile(a,[1,99]); X,Y=j%5*306,j//5*306; W.paste(Image.fromarray(np.clip((a-lo)/max(hi-lo,1)*255,0,255).astype("uint8")),(X,Y))
            for u,v in((-20,-5),(5,20)): d.line((X+150+u,Y+150,X+150+v,Y+150),fill="red",width=2); d.line((X+150,Y+150+u,X+150,Y+150+v),fill="red",width=2)
            d.rectangle((X,Y,X+30,Y+13),fill="cyan"); d.text((X+3,Y+1),f"{nm}{s*20+j:02d}",fill="black")
        W.save(f"{O}/{nm}{s}.png")
