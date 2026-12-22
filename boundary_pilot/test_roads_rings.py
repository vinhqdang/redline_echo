"""Do arterial roads along the boundary explain the donut gain? Also mean differences by distance ring with border fixed effects."""
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=os.path.join(ROOT,"data","pilot")
import sys,glob,numpy as np,pandas as pd
al=pd.concat(pd.read_pickle(f) for f in sorted(glob.glob(S+"/rp_*.pkl"))).reset_index(drop=True); al=al[abs(al.dist)<600].reset_index(drop=True)
V=["lst","ndvi"]; cell=lambda k:(al.x//k).astype(int).astype(str)+"_"+(al.y//k).astype(int).astype(str)
blk=pd.factorize(al.city+cell(2000))[0]; nb=blk.max()+1; rng=np.random.default_rng(3); NB=400
W=np.vstack([np.ones(nb)]+[np.bincount(rng.integers(0,nb,nb),minlength=nb) for _ in range(NB)])
FE={"1km":pd.factorize(al.city+al.pair+cell(1000))[0],"border":pd.factorize(al.city+al.pair+al.border)[0]}
def est(m,xs,w,fe):
    m=np.asarray(m); f=pd.factorize(fe[m])[0]; w=w[m]; X=np.c_[tuple(z[m] for z in xs)+tuple(al[v].values[m] for v in V)]; sw=np.bincount(f,w)
    for j in range(X.shape[1]): X[:,j]-=(np.bincount(f,w*X[:,j])/np.maximum(sw,1e-12))[f]
    X*=np.sqrt(w)[:,None]; b=blk[m]; k=X.shape[1]; G=np.array([[np.bincount(b,X[:,i]*X[:,j],nb) for j in range(k)] for i in range(k)]).transpose(2,0,1); A=np.tensordot(W,G,1); p=len(xs)
    return np.linalg.solve(A[:,:p,:p],A[:,:p,p:])[:,0,:]
x=al.dist.values; t=(x>0)*1.; one=np.ones(len(x))
rd=lambda g,bw,d,fe="1km":est(g&(abs(x)<bw)&(abs(x)>=d),(t,x/600,t*x/600),np.maximum(1-abs(x)/bw,1e-9),FE[fe])
ci=lambda z:f"{z[0]:+.4f} [{np.percentile(z[1:],2.5):+.4f},{np.percentile(z[1:],97.5):+.4f}]"
def groups(tol,cls="art"):
    return {"arterial":(al[f"{cls}{tol}"]>=2/3).values,"no big road":((al[f"art{tol}"]==0)&(al[f"coll{tol}"]==0)).values}
print("points",len(al)); al_=np.ones(len(al),bool)
print("=== TEST 1: raw vs donut100, by road class (1 km FE)")
for tol,cls in((40,"art"),(25,"art"),(60,"art"),(40,"art34")):
    g=groups(tol,cls); r={}
    for k,m in g.items():
        a,b=rd(m,400,0),rd(m,400,100); r[k]=(a,b)
        print(f"tol{tol} {cls:5} {k:12} n={m.sum():6} LST raw {ci(a[:,0])} donut {ci(b[:,0])} gain {ci(b[:,0]-a[:,0])} | NDVI raw {ci(a[:,1])} donut {ci(b[:,1])} gain {ci(b[:,1]-a[:,1])}")
    A,N=r["arterial"],r["no big road"]; print(f"   DIFF arterial-none: LST gain {ci((A[1]-A[0]-N[1]+N[0])[:,0])}  NDVI gain {ci((A[1]-A[0]-N[1]+N[0])[:,1])}  LST raw {ci((A[0]-N[0])[:,0])}")
g=groups(40)
print("=== boundary strip: |d|<50 minus mean of 100-250 m both sides (1 km FE)")
for k,m in dict(all=al_,**g).items():
    s=m&((abs(x)<50)|((abs(x)>=100)&(abs(x)<250))); e=est(s,((abs(x)<50)*1.,t),one,FE["1km"]); print(f"{k:12} LST {ci(e[:,0])}  NDVI {ci(e[:,1])}")
print("=== TEST 2: mean difference with border FE, by distance ring (published design = 0-100 m)")
R={}
for k,m in dict(all=al_,**g).items():
    for lo,hi in((0,100),(0,50),(50,100),(100,200),(200,300),(0,200)):
        e=est(m&(abs(x)>=lo)&(abs(x)<hi),(t,),one,FE["border"]); R[k,lo,hi]=e; print(f"{k:12} {lo:3}-{hi:3} m  LST {ci(e[:,0])}  NDVI {ci(e[:,1])}")
    print(f"{k:12} ratio 0-100 / 100-200: LST {ci(R[k,0,100][:,0]/R[k,100,200][:,0])}  NDVI {ci(R[k,0,100][:,1]/R[k,100,200][:,1])}")
print("=== 40 m profile, 1 km FE")
for k,m in g.items():
    s=m&(abs(x)<400); f=pd.factorize(FE["1km"][s])[0]; o={v:pd.Series(al[v].values[s]-(np.bincount(f,al[v].values[s])/np.bincount(f))[f]).groupby(np.floor(x[s]/40)*40+20).mean() for v in V}; print(k); print(pd.DataFrame(o).round(3).T.to_string())
