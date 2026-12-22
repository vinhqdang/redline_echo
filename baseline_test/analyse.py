"""Share of the border gap left once 1930s building age is equal. `python analyse.py raw` runs step 1 only."""
import sys

import numpy as np
import pandas as pd


def load(buf):
    d = pd.read_csv("baseline_test/border_gaps.csv", dtype={"hi": str, "lo": str})
    d = d[(d.buf == buf) & (d.n_hi > 0) & (d.n_lo > 0)].dropna(subset=["age_hi", "age_lo"]).copy()
    d["w"] = d.n_hi * d.n_lo / (d.n_hi + d.n_lo)
    d["age"] = d.age_lo - d.age_hi
    d["place"] = d.state + d.city
    for k in ("canopy", "imperv", "lst"):
        d[k] = d[f"{k}_lo"] - d[f"{k}_hi"]
    return d


def stats(d, y):
    d = d.dropna(subset=[y])
    raw = np.average(d[y], weights=d.w)
    m = d[d.age.abs() <= 3]
    X = np.column_stack([np.ones(len(d)), d.age])
    s = np.sqrt(d.w.values)
    b = np.linalg.lstsq(X * s[:, None], d[y].values * s, rcond=None)[0]
    same = np.average(m[y], weights=m.w)
    return np.array([raw, b[0], b[1], b[0] / raw, same, same / raw])


def boot(d, y, n=2000):
    rng = np.random.default_rng(0)
    g = [x for _, x in d.groupby("place")]
    return np.array([stats(pd.concat([g[i] for i in rng.integers(0, len(g), len(g))]), y) for _ in range(n)])


if __name__ == "__main__":
    raw_only = sys.argv[1:] == ["raw"]
    for buf in (100, 300):
        d = load(buf)
        print(f"\n{buf} m: {len(d)} borders, {d.place.nunique()} cities, {(d.age.abs() <= 3).sum()} with age gap <= 3 y, mean age gap {np.average(d.age, weights=d.w):.1f} y")
        for y in ("canopy", "imperv", "lst"):
            e, b = stats(d, y), boot(d, y, 500 if raw_only else 2000)
            lo, hi = np.percentile(b, [2.5, 97.5], axis=0)
            names = ["raw gap", "gap at equal age", "per year of age", "share left", "gap, age within 3 y", "share, age within 3 y"]
            for i in range(1 if raw_only else 6):
                print(f"  {y:7s} {names[i]:22s} {e[i]:+.3f} [{lo[i]:+.3f}, {hi[i]:+.3f}]")
