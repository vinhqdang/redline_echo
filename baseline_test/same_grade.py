"""Share of the different-grade gap beyond what income and age gaps produce at same-grade borders."""

import numpy as np
import pandas as pd

from income import inc
from checks_data import black


def load(buf):
    d = pd.read_csv("baseline_test/border_gaps_all.csv", dtype={"hi": str, "lo": str})
    d = d[(d.buf == buf) & (d.n_hi > 0) & (d.n_lo > 0)].copy()
    for s in ("hi", "lo"):
        key = list(zip(d.state, d.city, d[s]))
        d[f"inc_{s}"] = [inc.get(k, np.nan) for k in key]
        d[f"black_{s}"] = [black.get(k, np.nan) for k in key]
    d["w"] = d.n_hi * d.n_lo / (d.n_hi + d.n_lo)
    d["loginc"] = np.log(d.inc_lo / d.inc_hi)
    d["age"] = d.age_lo - d.age_hi
    d["built"] = d.improved_lo - d.improved_hi
    d["blk"] = d.black_lo - d.black_hi
    for k in ("canopy", "imperv", "lst"):
        d[k] = d[f"{k}_lo"] - d[f"{k}_hi"]
    d["place"] = d.state + d.city
    d["same"] = d.pair.str[0] == d.pair.str[1]
    return d.dropna(subset=["loginc", "age", "canopy", "imperv", "lst"])


def fit(d, y, xs):
    s, t = d[d.same], d[~d.same]
    r = np.sqrt(s.w.values)[:, None]
    b = np.linalg.lstsq(s[xs].values * r, s[y].values * r[:, 0], rcond=None)[0]
    raw = np.average(t[y], weights=t.w)
    exp = np.average(t[xs].values, axis=0, weights=t.w) @ b
    return np.r_[raw, exp, raw - exp, 1 - exp / raw, b]


def boot(d, y, xs, n):
    g = [x for _, x in d.groupby("place")]
    rng = np.random.default_rng(0)
    return np.array([fit(pd.concat([g[i] for i in rng.integers(0, len(g), len(g))]), y, xs) for _ in range(n)])


def show(d, y, xs, n=2000, tag=""):
    e, b = fit(d, y, xs), boot(d, y, xs, n)
    lo, hi = np.percentile(b, [2.5, 97.5], axis=0)
    c = lambda i, f="+.2f": f"{e[i]:{f}} [{lo[i]:{f}}, {hi[i]:{f}}]"
    print(f"  {tag}{y:6s} raw {c(0)} expected {c(1)} beyond {c(2)} share beyond {c(3)} b would need x{e[0] / e[1]:.1f}")
    print("         slopes", {x: c(4 + i, "+.3f") for i, x in enumerate(xs)})


if __name__ == "__main__":
    base = ["loginc", "age"]
    for buf in (100, 300):
        d = load(buf)
        s, t = d[d.same], d[~d.same]
        print(f"\n{buf} m: {len(s)} same-grade {s.pair.value_counts().to_dict()}, {len(t)} different-grade, {d.place.nunique()} cities")
        print(f"  spread (sd) same/different: log income {s.loginc.std():.2f}/{t.loginc.std():.2f}, age {s.age.std():.1f}/{t.age.std():.1f}")
        for y in ("canopy", "imperv", "lst"):
            show(d, y, base)
    d = load(100)
    print("\nBy grade pair, slopes from same-grade borders of the two grades involved")
    for p in ("AB", "BC", "CD"):
        show(d[(d.pair == p) | d.pair.isin([p[0] * 2, p[1] * 2])], "canopy", base, 1000, p + " ")
    e = d.dropna(subset=["built", "blk"])
    print(f"\nWith percent improved and Black share: {e.same.sum()} same-grade, {(~e.same).sum()} different-grade")
    for y in ("canopy", "imperv", "lst"):
        show(e, y, base + ["built", "blk"], 1000)
