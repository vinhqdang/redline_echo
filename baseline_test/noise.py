"""Exploratory, added after the primary result: house price on the same form as a second reading of status.
Instrumenting one noisy measure with the other undoes shrinkage if their errors are unrelated."""
import json

import numpy as np
import pandas as pd

from income import income
from same_grade import load

price, raw = {}, {}
for k, _, _, forms in json.load(open("data/holc_forms/ads_all.json")):
    for lab, v in (forms.items() if isinstance(forms, dict) else ()):
        a = v.get("areaDesc") if isinstance(v, dict) else None
        c = a.get("3") if isinstance(a, dict) else None
        j = c.get("j") if isinstance(c, dict) else None
        if isinstance(j, dict) and isinstance(j.get("2"), str) and j["2"].strip():
            raw[k[0], k[1], lab] = j["2"]
            price[k[0], k[1], lab] = income(j["2"])


def iv(d, y, x, z):
    s, t = d[d.same], d[~d.same]
    w = s.w.values[:, None]
    Z, X = s[[z, "age"]].values, s[[x, "age"]].values
    b = np.linalg.solve((Z * w).T @ X, (Z * w).T @ s[y].values)
    r = np.average(t[y], weights=t.w)
    e = np.average(t[[x, "age"]].values, axis=0, weights=t.w) @ b
    return np.array([r, e, 1 - e / r, b[0]])


if __name__ == "__main__":
    ks = list(raw)
    print([(raw[ks[i]], price[ks[i]]) for i in np.random.default_rng(5).integers(0, len(ks), 18)])
    for buf in (100, 300):
        d = load(buf)
        for s in ("hi", "lo"):
            d[f"p_{s}"] = [price.get(k, np.nan) for k in zip(d.state, d.city, d[s])]
        d["logp"] = np.log(d.p_lo / d.p_hi)
        d = d.dropna(subset=["logp"])
        s, t = d[d.same], d[~d.same]
        print(f"\n{buf} m: {len(s)} same-grade, {len(t)} different-grade; sd log price {s.logp.std():.2f}/{t.logp.std():.2f}; "
              f"corr(income gap, price gap) same {s.loginc.corr(s.logp):.2f} different {t.loginc.corr(t.logp):.2f}")
        g = [x for _, x in d.groupby("place")]
        rng = np.random.default_rng(0)
        draws = [pd.concat([g[i] for i in rng.integers(0, len(g), len(g))]) for _ in range(1000)]
        for y in ("canopy", "imperv", "lst"):
            for name, x, z in (("price, plain", "logp", "logp"), ("income by price", "loginc", "logp"), ("price by income", "logp", "loginc")):
                e = iv(d, y, x, z)
                b = np.array([iv(q, y, x, z) for q in draws])
                lo, hi = np.percentile(b, [2.5, 97.5], axis=0)
                print(f"  {y:6s} {name:16s} raw {e[0]:+.2f} expected {e[1]:+.2f} [{lo[1]:+.2f}, {hi[1]:+.2f}] share beyond {e[2]:+.2f} [{lo[2]:+.2f}, {hi[2]:+.2f}] slope {e[3]:+.2f} [{lo[3]:+.2f}, {hi[3]:+.2f}]")
