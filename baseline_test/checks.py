"""Secondary checks: extra baseline controls, grade pair, age-gap bins, noise in the age estimate."""
import json
import re

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from analyse import load

black = {}
for k, y, f, forms in json.load(open("data/holc_forms/ads_all.json")):
    for lab, v in (forms.items() if isinstance(forms, dict) else ()):
        t = ((v.get("areaDesc") or {}).get("2") or {}) if isinstance(v, dict) else {}
        t = t.get("d") if isinstance(t, dict) else None
        if isinstance(t, dict):
            m = re.search(r"\d+(\.\d+)?", str(t.get("2")))
            black[k[0], k[1], lab] = float(m[0]) if m else (0.0 if re.match(r"\s*(no|0)", str(t.get("1")), re.I) else np.nan)
d = load(100)
d["black"] = [black.get((s, c, b), np.nan) - black.get((s, c, a), np.nan) for s, c, a, b in zip(d.state, d.city, d.hi, d.lo)]
d["built"] = d.improved_lo - d.improved_hi
for y in ("canopy", "imperv"):
    print("\n" + y)
    f = d.dropna(subset=["black", "built"])
    for name, s, rhs in (("all, no control", d, "1"), ("all, age", d, "age"), ("full-form sample, no control", f, "1"),
                         ("full-form sample, age+built+black", f, "age+built+black")):
        m = smf.wls(f"{y} ~ {rhs}", s, weights=s.w).fit(cov_type="cluster", cov_kwds={"groups": s.place.astype("category").cat.codes})
        print(f"  {name:36s} n={len(s)} intercept={m.params['Intercept']:+.2f} (se {m.bse['Intercept']:.2f})", {k: round(v, 3) for k, v in m.params.items() if k != "Intercept"})
    for p, g in d.groupby("pair"):
        if len(g) > 50:
            m = np.average(g[y], weights=g.w)
            b = smf.wls(f"{y} ~ age", g, weights=g.w).fit().params
            print(f"  {p} n={len(g)} raw={m:+.2f} at equal age={b.Intercept:+.2f}")
    b = pd.cut(d.age, [-100, -10, -3, 3, 10, 20, 100])
    print("  by age gap:", {str(k): (len(g), round(np.average(g[y], weights=g.w), 2)) for k, g in d.groupby(b, observed=True)})
