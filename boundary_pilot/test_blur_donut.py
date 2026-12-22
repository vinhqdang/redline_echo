"""Pooled 10-city boundary estimates: thermal-pixel degradation of NDVI, donut samples, fake boundaries, profile fit."""
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=os.path.join(ROOT,"data","pilot")
import sys,glob,numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
from scipy.stats import norm
D={f:pd.read_csv(f) for f in sorted(glob.glob(S+"/pts_*.csv"))}
V=["lst","ndvi","ndvi90","ndvi_g60"]
def wls(g,bw,c=0,donut=0):
    x=g.dist.values; r=x-c; m=(abs(r)<bw)&(abs(r)>=donut)
    if c: m&=(np.sign(x)==np.sign(c))
    if m.sum()<200: return None
    r=r[m]; t=(r>0)*1.; X=np.c_[np.ones(m.sum()),t,r,t*r]; w=1-abs(r)/bw; Y=g[V].values[m]
    B=np.linalg.inv((X*w[:,None]).T@X); b=B@((X*w[:,None]).T@Y); e=Y-X@b
    cl=pd.factorize((g.x.values[m]//1000).astype(int)*100000+(g.y.values[m]//1000).astype(int))[0]; se=[]
    for j in range(len(V)):
        U=np.zeros((cl.max()+1,4)); np.add.at(U,cl,X*(w*e[:,j])[:,None]); se.append(np.sqrt((B@(U.T@U)@B)[1,1]))
    return b[1],np.array(se)
def pool(a):
    y,s=np.array(a).T; w=1/s**2; f=(w*y).sum()/w.sum(); Q=(w*(y-f)**2).sum(); t=max(0,(Q-len(y)+1)/(w.sum()-(w**2).sum()/w.sum())); w=1/(s*s+t); return (w*y).sum()/w.sum(),w.sum()**-.5
def P(bw,c=0,d=0,sel=lambda g:g):
    R=[wls(sel(g),bw,c,d) for g in D.values()]; R=[r for r in R if r]; return [pool([(r[0][j],r[1][j]) for r in R]) for j in range(len(V))]
def show(l,r): print(f"{l:28}"+" ".join(f"{v}={e:+.4f}({s:.4f})" for v,(e,s) in zip(V,r)))
print(len(D),"cities",sum(map(len,D.values())),"points"); print("--- baseline")
base={b:P(b) for b in(200,400,600)}
for b,r in base.items(): show(f"bw{b}",r)
print("--- donut")
for b in(400,600):
    for d in(50,100,150): show(f"bw{b} donut{d}",P(b,d=d))
print("--- fake boundary at +/-500 (bw400), same donuts")
for c in(500,-500):
    for d in(0,100): show(f"c={c} donut{d}",P(400,c,d))
# profile model with city-pair fixed effects and slopes per side
al=pd.concat(D.values()); al=al[abs(al.dist)<=600]; x=al.dist.values
fe=pd.factorize(al.city+al.pair)[0]; blk=pd.factorize(al.city+"_"+(al.x//2000).astype(int).astype(str)+"_"+(al.y//2000).astype(int).astype(str))[0]
nb=blk.max()+1; ids=[]; sds=np.arange(1,181,6)
Z=[np.minimum(x,0)/600,np.maximum(x,0)/600]+[(x/600)**k for k in(2,3)]+[norm.cdf(x/s) for s in sds]
M=np.c_[tuple(Z)+tuple(al[v].values for v in V)]
M=M-pd.DataFrame(M).groupby(fe).transform("mean").values
k=M.shape[1]; G=np.zeros((nb,k,k))
o=np.argsort(blk); idx=np.split(o,np.cumsum(np.bincount(blk))[:-1])
for b,i in enumerate(idx): G[b]=M[i].T@M[i]
def fit(A,j,cols,free=True):
    yj=k-len(V)+j; best=(1e99,)
    for q in (range(len(sds)) if free else [None]):
        c=cols+([4+q] if free else []); sol=np.linalg.solve(A[np.ix_(c,c)],A[c,yj]); sse=A[yj,yj]-sol@A[c,yj]
        if sse<best[0]: best=(sse,sds[q] if free else 0,sol[-1])
    return best
A=G.sum(0); rng=np.random.default_rng(1); BW=[np.bincount(rng.integers(0,nb,nb),minlength=nb) for _ in range(300)]; BA=[np.tensordot(w,G,1) for w in BW]
print("--- profile fit: jump*Phi(x/sd)+slopes; block bootstrap 95%;",nb,"blocks")
res={}
for name,cols in(("linear slopes",[0,1]),("slopes+quad+cubic",[0,1,2,3])):
    for j,v in enumerate(V):
        f=fit(A,j,cols); B=np.array([fit(a,j,cols)[1:] for a in BA]); res[name,v]=(f,B); q=np.percentile(B,[2.5,97.5],axis=0)
        print(f"{name:18} {v:9} jump={f[2]:+.4f} [{q[0,1]:+.4f},{q[1,1]:+.4f}] sd={f[1]}m [{q[0,0]:.0f},{q[1,0]:.0f}]")
B1,B2=res["linear slopes","lst"][1],res["linear slopes","ndvi"][1]; d=B1[:,0]-B2[:,0]; print("LST sd minus NDVI sd: ",np.percentile(d,[2.5,50,97.5]))
print("--- 40 m profile (city-pair FE removed)"); bb=pd.cut(x,np.arange(-400,401,40)); pr=pd.DataFrame(M[:,-len(V):],columns=V).groupby(np.asarray(bb.codes)).mean(); pr=pr[pr.index>=0]; pr.index=[int(-380+40*i) for i in pr.index]; print(pr.round(4).T.to_string())
# per-city donut contrast
print("--- per-city LST bw400: raw, donut100");
for f,g in D.items(): a,b=wls(g,400),wls(g,400,0,100); print(f"{g.city.iloc[0]:22}{a[0][0]:+.2f} ({a[1][0]:.2f})  {b[0][0]:+.2f} ({b[1][0]:.2f})")
