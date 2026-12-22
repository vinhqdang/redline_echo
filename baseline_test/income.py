"""Exploratory, added after seeing the age result: family income on the 1937 form as a baseline difference."""
import json
import re

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from analyse import load


def income(x):
    x = str(x or "")
    n = [float(v.replace(",", "")) * (1000 if m else 1) for v, m in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(M\b)?", x) if v.strip(",")]
    n = [v for v in n if v > 0]
    if len(n) > 1 and n[0] < 100 <= n[1]:      # "3-5000" or "25 - 50,000"
        n[0] *= 1000
    n = [v for v in n if 300 <= v <= 100000]
    return np.mean(n[:2]) if n else np.nan


raw = {}
for k, y, f, forms in json.load(open("data/holc_forms/ads_all.json")):
    for lab, v in (forms.items() if isinstance(forms, dict) else ()):
        a = v.get("areaDesc") if isinstance(v, dict) else None
        if isinstance(a, dict) and isinstance(a.get("2"), dict) and isinstance(a["2"].get("b"), str):
            raw[k[0], k[1], lab] = a["2"]["b"]
inc = {k: income(v) for k, v in raw.items()}
if __name__ == "__main__":
    keys = [k for k in raw if raw[k].strip()]
    rng = np.random.default_rng(3)
    print([(raw[keys[i]], inc[keys[i]]) for i in rng.integers(0, len(keys), 24)])
    for buf in (100, 300):
        d = load(buf)
        for s in ("hi", "lo"):
            d[f"inc_{s}"] = [inc.get(k, np.nan) for k in zip(d.state, d.city, d[s])]
        d["loginc"] = np.log(d.inc_lo / d.inc_hi)
        d = d.dropna(subset=["loginc"])
        print(f"\n{buf} m, {len(d)} borders, {d.place.nunique()} cities; lower side income ratio {np.exp(np.average(d.loginc, weights=d.w)):.2f}; within 10%: {(d.loginc.abs() < .1).sum()}")
        for y in ("canopy", "imperv", "lst"):
            e = d.dropna(subset=[y])
            g = [x for _, x in e.groupby("place")]
            X = lambda q: np.column_stack([np.ones(len(q)), q.loginc, q.age]) * np.sqrt(q.w.values)[:, None]
            left = lambda q: np.linalg.lstsq(X(q), q[y].values * np.sqrt(q.w.values), rcond=None)[0][0] / np.average(q[y], weights=q.w)
            r = np.random.default_rng(0)
            b = [left(pd.concat([g[i] for i in r.integers(0, len(g), len(g))])) for _ in range(1000)]
            print(f"  {y} share left at equal income and age: {left(e):.2f} [{np.percentile(b, 2.5):.2f}, {np.percentile(b, 97.5):.2f}]")
            for rhs in ("1", "age", "loginc", "loginc+age"):
                m = smf.wls(f"{y} ~ {rhs}", e, weights=e.w).fit(cov_type="cluster", cov_kwds={"groups": e.place.astype("category").cat.codes})
                print(f"  {y} ~ {rhs:11s} intercept {m.params['Intercept']:+.2f} (se {m.bse['Intercept']:.2f})", {k: (round(v, 3), round(m.pvalues[k], 3)) for k, v in m.params.items() if k != "Intercept"})
            s = e[e.loginc.abs() < .1]
            print(f"  {y} income within 10%: {np.average(s[y], weights=s.w):+.2f}")
