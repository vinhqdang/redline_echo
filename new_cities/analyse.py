"""Test from PLAN.md, both sets of cities together, and how well grades find low-canopy areas."""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "baseline_test")


def prep(d):
    d = d.dropna(subset=["age_hi", "age_lo", "inc_hi", "inc_lo"]).copy()
    d["w"] = d.n_hi * d.n_lo / (d.n_hi + d.n_lo)
    d["age"], d["loginc"] = d.age_lo - d.age_hi, np.log(d.inc_lo / d.inc_hi)
    for y in ("canopy", "lst"):
        d[y] = d[f"{y}_lo"] - d[f"{y}_hi"]
    d["place"] = d.state + d.city
    return d


def est(M):
    """M: columns gap, 1, loginc, age, all times sqrt(w); returns raw gap, gap at equal income and age, share left."""
    y, X = M[:, 0], M[:, 1:]
    raw = (X[:, 0] @ y) / (X[:, 0] @ X[:, 0])
    b = np.linalg.lstsq(X, y, rcond=None)[0][0]
    return raw, b, b / raw


def test(d, y, n=2000):
    d = d.dropna(subset=[y])
    s = np.sqrt(d.w.to_numpy())[:, None]
    M = np.column_stack([d[y], np.ones(len(d)), d.loginc, d.age]) * s
    g = [M[i] for i in d.groupby("place").indices.values()]
    r = np.random.default_rng(0)
    b = np.array([est(np.concatenate([g[i] for i in r.integers(0, len(g), len(g))])) for _ in range(n)])
    return est(M), np.percentile(b, [2.5, 97.5], axis=0), len(d), len(g)


new = prep(pd.read_csv("new_cities/gaps.csv", dtype={"hi": str, "lo": str}))
from income import inc  # noqa: E402  (income on the 1937 forms, as in the first test)
o = pd.read_csv("baseline_test/border_gaps.csv", dtype={"hi": str, "lo": str})
o = o[(o.buf == 100) & (o.n_hi > 0) & (o.n_lo > 0)]
for s in ("hi", "lo"):
    o[f"inc_{s}"] = [inc.get(k, np.nan) for k in zip(o.state, o.city, o[s])]
old = prep(o)
both = pd.concat([new, old])
rows = []
for y in ("canopy", "lst"):
    for n, d in (("new cities", new), ("first set", old), ("together", both)):
        if d[y].notna().sum() < 50:
            continue
        e, (lo, hi), nb, nc = test(d, y)
        for i, q in enumerate(("raw gap", "gap at equal income and age", "share left")):
            rows.append((y, n, q, e[i], lo[i], hi[i], nb, nc))
R = pd.DataFrame(rows, columns="outcome cities quantity estimate lo hi borders n_cities".split())
R.to_csv("new_cities/results.csv", index=False, float_format="%.4f")
print(R.round(2).to_string(index=False))
q = R[(R.outcome == "canopy") & (R.cities == "new cities")].set_index("quantity")
ok = q.hi["raw gap"] < 0 and q.estimate["share left"] <= .8 and q.hi["share left"] < 1
print("\nfirst result repeated in new cities:", ok)
print("income ratio", round(np.exp(np.average(new.loginc, weights=new.w)), 2), "age gap", round(np.average(new.age, weights=new.w), 1))

a = pd.read_csv("tree_text/areas.csv")
a["place"] = a.state + a.city
for name, w in (("areas", np.ones(len(a))), ("hectares", a.ha.to_numpy())):
    a["w"] = w
    m = lambda k: (a.canopy * a.w).groupby([a[c] for c in k]).transform("sum") / a.groupby(k).w.transform("sum")
    tot, res = a.canopy - m(["place"]), a.canopy - m(["place", "grade"])
    pooled = tot - (tot * a.w).groupby(a.grade).transform("sum") / a.groupby("grade").w.transform("sum")
    s = a.sort_values(["place", "canopy"])
    low = ((s.groupby("place").w.cumsum() - s.w / 2) / s.groupby("place").w.transform("sum") <= .25).reindex(a.index)
    sh = lambda c, base: round((a.w * (c & base)).sum() / (a.w * base).sum(), 3)
    D, CD = a.grade == "D", a.grade.isin(["C", "D"])
    print(f"\nby {name}: within-city variation explained by grade {1 - (a.w * res**2).sum() / (a.w * tot**2).sum():.3f}"
          f" (common grade means {1 - (a.w * pooled**2).sum() / (a.w * tot**2).sum():.3f})")
    print("  share of all that is D", sh(D, a.w > 0), "| C or D", sh(CD, a.w > 0))
    print("  lowest-quarter canopy: graded D", sh(D, low), "| C or D", sh(CD, low), "| A or B", sh(~CD, low))
    print("  graded D: not in lowest quarter", sh(~low, D), "| above city median",
          sh(((s.groupby("place").w.cumsum() - s.w / 2) / s.groupby("place").w.transform("sum") > .5).reindex(a.index), D))
