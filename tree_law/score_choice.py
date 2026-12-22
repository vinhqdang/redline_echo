"""Cross-validation in design areas behind section 2b of PLAN.md. Run from the repo root."""
import sys;import analyse as A,pandas as pd,numpy as np,warnings;warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression; from sklearn.ensemble import HistGradientBoostingClassifier as H
from sklearn.preprocessing import SplineTransformer,StandardScaler; from sklearn.pipeline import make_pipeline; from sklearn.model_selection import GroupKFold; from sklearn.metrics import roc_auc_score
d=A.load(); d=d[d.design].reset_index(drop=True)
d["gap"]=(d.goal-d.canopy); d["heat_rank"]=A.cum_share(d,"heat"); 
top=d.groupby("muni").canopy.transform("median"); d["rel"]=d.canopy/top.clip(lower=.01)
F={"rank":["canopy_rank"],"rank+level":["canopy_rank","canopy","rel"],"+goal":["canopy_rank","canopy","rel","goal"],"+heat":["canopy_rank","canopy","rel","goal","heat_rank"],
"+holc":["canopy_rank","canopy","rel","goal","heat_rank","a_share","b_share","c_share","d_share"]}
P=d["pop"].to_numpy(float);T=d.target.to_numpy(float); w=P/P.mean()
def rep(n,s,extra=""):
    r=[]
    for b in (.1,.2,.3):
        x=A.top_share(d,s,b); r.append(100*x@T/T.sum())
    x=A.top_share(d,s,.2); g=pd.DataFrame(dict(u=d.muni,a=x*T,b=T)).groupby("u").sum(); r.append((100*g.a/g.b).mean())
    B=A.Boot(d); q=B.share(x,T)-B.share(A.top_share(d,-d.tes,.2),T); r+=list(np.percentile(q[1:],[2.5,97.5]))
    print(f"{n:28s}"," ".join(f"{v:6.1f}" for v in r),extra)
print("reach at 10/20/30, mean of cities at 20, interval of gain over TES at 20")
for n,s in A.scores(d).items(): rep(n,s)
gk=list(GroupKFold(13).split(d,groups=d.ua))
for n,c in F.items():
    for m in ("logit","gb"):
        p=np.zeros(len(d)); X=d[c].to_numpy()
        for a,b in gk:
            if m=="logit":
                f=make_pipeline(SplineTransformer(5),StandardScaler(),LogisticRegression(C=1,max_iter=500)); f.fit(X[a],d.dark[a],logisticregression__sample_weight=w[a])
            else:
                f=H(max_iter=150,learning_rate=.05,max_leaf_nodes=8,min_samples_leaf=100,random_state=0).fit(X[a],d.dark[a],sample_weight=w[a])
            p[b]=f.predict_proba(X[b])[:,1]
        rep(f"{m} {n}",d.lowinc.fillna(0)*p,f"auc {roc_auc_score(d.dark,p):.3f}")
ny=d.muni=="New York, NY"; print("NY share of pop",P[ny].sum()/P.sum()); print(d[ny].source.value_counts().head(3)); print(d.source.value_counts().head(8))
print("corr rank canopy/veg by city",d.groupby("muni").apply(lambda g:g.canopy.corr(g.veg15,method="spearman")).describe().round(2).to_dict())
