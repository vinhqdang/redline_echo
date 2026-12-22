"""Stress tests: local (1 km cell x pair) fixed effects, off-centre transition, road dip, water; paired bootstrap."""
import os; ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=os.path.join(ROOT,"data","pilot")
import sys,glob,numpy as np,pandas as pd
from scipy.stats import norm
al=pd.concat(pd.read_csv(f) for f in sorted(glob.glob(S+"/pts_*.csv"))); al=al[abs(al.dist)<=600].reset_index(drop=True)
V=["lst","ndvi","ndvi90","ndvi_g60"]; rng=np.random.default_rng(2); NB=200
cp=al.city+al.pair; cell=lambda k:(al.x//k).astype(int).astype(str)+"_"+(al.y//k).astype(int).astype(str)
def gram(d,fe,cols):
    M=np.c_[tuple(cols)+tuple(d[v].values for v in V)+(np.ones(len(d)),)]
    return M
def boot(M,w,fe,blk):
    # weighted within-FE demeaning, then block sums
    f=pd.factorize(fe)[0]; sw=np.bincount(f,w); X=M[:,:-1].copy()
    for j in range(X.shape[1]): X[:,j]-=(np.bincount(f,w*X[:,j])/np.maximum(sw,1e-12))[f]
    b=pd.factorize(blk)[0]; o=np.argsort(b,kind="stable"); n=np.bincount(b); X=X[o]*np.sqrt(w[o])[:,None]; G=np.array([z.T@z for z in np.split(X,np.cumsum(n)[:-1])])
    W=np.vstack([np.ones(len(n))]+[np.bincount(rng.integers(0,len(n),len(n)),minlength=len(n)) for _ in range(NB)]); return np.tensordot(W,G,1)
def rd(sub,bw,donut,fe):
    m=(abs(al.dist)<bw)&(abs(al.dist)>=donut)&sub; d=al[m]; r=d.dist.values; t=(r>0)*1.
    A=boot(gram(d,fe[m],(t,r/600,t*r/600)),1-abs(r)/bw,fe[m],BLK[m]); return np.array([[np.linalg.solve(a[:3,:3],a[:3,3+j])[0] for j in range(4)] for a in A])
BLK=al.city+cell(2000); allp=pd.Series(True,index=al.index)
ci=lambda z:f"{z[0]:+.4f} [{np.percentile(z[1:],2.5):+.4f},{np.percentile(z[1:],97.5):+.4f}]"
for lab,fe,sub in(("city-pair FE",cp,allp),("1 km cell x pair FE",cp+cell(1000),allp),("1 km FE, no water/bare NDVI<.1",cp+cell(1000),al.ndvi>.1)):
    print("==",lab)
    for bw in(200,400,600):
        rng=np.random.default_rng(2); a=rd(sub,bw,0,fe); print(f"bw{bw} donut0   LST {ci(a[:,0])}  NDVI {ci(a[:,1])}  | ndvi90/ndvi ratio {ci(a[:,2]/a[:,1])}")
        if bw>200:
            rng=np.random.default_rng(2); b=rd(sub,bw,100,fe); print(f"bw{bw} donut100 LST {ci(b[:,0])}  NDVI {ci(b[:,1])}  | gain LST {ci(b[:,0]-a[:,0])}")
print("== profile: jump*Phi((x-c)/s)+side slopes, 1 km FE; +dip = extra Gaussian bump (sd 40 m) at boundary")
x=al.dist.values; ss=list(range(5,186,12)); cs=list(range(-120,61,20)); fe=cp+cell(1000); w=np.ones(len(al))
K=[(c,s) for c in cs for s in ss]; base=[np.minimum(x,0)/600,np.maximum(x,0)/600,np.exp(-x**2/3200)]
bn=np.round(x/10)*10
NB=100; P=boot(gram(al,fe,tuple(base)+tuple(norm.cdf((bn-c)/s) for c,s in K)),w,fe,BLK); n=3+len(K)
def fit(A,j,cols,ks):
    y=n+j; best=(1e99,)
    for q in ks:
        c=cols+[3+q]; b=np.linalg.solve(A[np.ix_(c,c)],A[c,y]); e=A[y,y]-b@A[c,y]
        if e<best[0]: best=(e,)+K[q]+(b[-1],)
    return best
c0=[q for q,k in enumerate(K) if k[0]==0]; al_=range(len(K))
for lab,cols,ks in(("centred",[0,1],c0),("free centre",[0,1],al_),("centred+dip",[0,1,2],c0),("free+dip",[0,1,2],al_)):
    for j in(0,1,2):
        R=np.array([fit(a,j,cols,ks) for a in P]); null=np.linalg.solve(P[0][np.ix_(cols,cols)],P[0][cols,n+j]); sn=P[0][n+j,n+j]-null@P[0][cols,n+j]
        q=np.percentile(R[1:],[2.5,97.5],axis=0); print(f"{lab:12} {V[j]:7} jump={R[0,3]:+.4f} [{q[0,3]:+.4f},{q[1,3]:+.4f}] sd={R[0,2]:.0f} [{q[0,2]:.0f},{q[1,2]:.0f}] centre={R[0,1]:.0f} [{q[0,1]:.0f},{q[1,1]:.0f}] SSE cut {1-R[0,0]/sn:.5f}")
print("== 40 m profile, 1 km FE"); f=pd.factorize(fe)[0]; out={}
for v in V[:3]: z=al[v].values-(np.bincount(f,al[v])/np.bincount(f))[f]; out[v]=pd.Series(z).groupby(np.floor(x/40)*40+20).mean()
o=pd.DataFrame(out); print(o[(o.index>-420)&(o.index<420)].round(4).T.to_string())
