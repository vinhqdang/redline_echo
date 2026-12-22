"""If the true surface is a pure step at the boundary, what does our RD estimator return after
100 m thermal blur + boundary misplacement? And if it is a pure ramp with no step?"""
import numpy as np
rng=np.random.default_rng(0)
fine=5; x=np.arange(-3000,3000,fine)+fine/2
def blur(y,fwhm):
    if not fwhm: return y
    s=fwhm/2.355; k=np.arange(-600,601,fine); w=np.exp(-k**2/(2*s*s)); w/=w.sum()
    return np.convolve(np.pad(y,len(k)//2,mode="edge"),w,"valid")
def rd(y,bw,c=0,donut=0,side=0):
    r=x-c; m=(abs(r)<=bw)&(abs(r)>=donut)
    if side: m&=(np.sign(x)==side)
    t=(r>0).astype(float); X=np.c_[np.ones_like(x),t,r,t*r][m]; w=np.sqrt(1-abs(r[m])/bw+1e-12)
    return np.linalg.lstsq(X*w[:,None],y[m]*w,rcond=None)[0][1]
def shift(y,sd):  # average over georeferencing error of the boundary
    if not sd: return y
    return blur(y,sd*2.355)
step=(x>0).astype(float)
print("PURE STEP of 1.0  | bw200 bw400 bw600 | placebo +200/-200 | donut100: bw400 bw600")
for f in (0,100,150,200):
    for sd in (0,30,60):
        y=shift(blur(step,f),sd)
        print(f"fwhm={f:3} georef_sd={sd:2} | "+" ".join(f"{rd(y,b):.2f}" for b in (200,400,600))+f" | {rd(y,200,200,side=1):+.2f} {rd(y,200,-200,side=-1):+.2f} | {rd(y,400,donut=100):.2f} {rd(y,600,donut=100):.2f}")
print("\nNO STEP, smooth transition of total size 1 (logistic, width L)")
for L in (50,100,200,400):
    y=1/(1+np.exp(-x/L)); print(L," ".join(f"{rd(y,b):.2f}" for b in (200,400,600)), f"| {rd(y,200,200,side=1):+.2f} {rd(y,200,-200,side=-1):+.2f}")
print("\nobserved LST .062 .161 .222 | placebo -.052 -.026 ; ratios", .062/.222,.161/.222)
print("observed NDVI ratios", 7/17,13/17)
