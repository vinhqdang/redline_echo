"""Eligibility rules for tree planting: choice in design areas, one test in locked areas. See PLAN.md.

python analyse.py design   chooses the rule and writes tree_law/chosen.json
python analyse.py locked   opens the locked areas once and writes tree_law/results.csv
"""
import itertools
import json
import sys

import numpy as np
import pandas as pd

SEED, DRAWS = 20261222, 5000


def cum_share(d, col):
    """Share of the municipality's residents in block groups with a lower value (midpoint)."""
    s = d.sort_values(["muni", col, "geoid"])
    c = s.groupby("muni")["pop"].cumsum() - s["pop"] / 2
    return (c / s.groupby("muni")["pop"].transform("sum")).reindex(d.index)


def load(path="tree_law/blockgroups.csv"):
    d = pd.read_csv(path, dtype={"geoid": str})
    d["muni"] = d.place + ", " + d.st
    d["ua"] = d.muni.map(d.groupby(["muni", "ua"])["pop"].sum().reset_index().sort_values("pop").groupby("muni").ua.last())
    d["low_n"] = d["pop"] * d.lowinc.fillna(0)
    d["dark"] = cum_share(d, "veg15") <= .25
    d["target"] = d.low_n * d.dark
    d["canopy_rank"] = cum_share(d, "canopy")
    top = d[d.canopy_rank <= .9].groupby("muni").canopy.max()
    d["short"] = (d.muni.map(top) - d.canopy).clip(lower=0)
    u = d.groupby("ua")["pop"].sum().sort_values(ascending=False).index.to_numpy()
    r = np.random.default_rng(SEED)
    design = set()
    for i in range(0, len(u), 2):
        p = u[i:i + 2]
        design.add(p[r.integers(len(p))])
    d["design"] = d.ua.isin(design)
    return d.reset_index(drop=True)


def clauses(d):
    c = {"D": d.d_share >= .5, "CD": d.c_share + d.d_share >= .5, "housing": d.hud == 1, "epa": d.epa == 1, "svi": d.svi >= .75}
    c |= {f"income{x}": d.inc_ratio <= x / 100 for x in (60, 75, 90)}
    c |= {f"unemp{x}": d.unemp_ratio > x for x in (1, 1.25, 1.5)}
    c |= {f"canopy_low{x}": d.canopy_rank <= x / 100 for x in (20, 30, 40, 50)}
    c |= {f"canopy_goal{x}": d.canopy < d.goal * x / 100 for x in (40, 60, 80)}
    return {k: v.fillna(False).to_numpy(bool) for k, v in c.items()}


def rules(names):
    for a in names:
        yield (a,), a
    for a, b in itertools.combinations(names, 2):
        yield (a, b), f"{a} and {b}"
        yield (a, b), f"{a} or {b}"
    for t in itertools.combinations(names, 3):
        yield t, " and ".join(t)
        yield t, " or ".join(t)
        for c in t:
            a, b = [x for x in t if x != c]
            yield t, f"({a} and {b}) or {c}"
            yield t, f"({a} or {b}) and {c}"


def apply(rule, c):
    e = " ".join(rule.replace("(", "( ").replace(")", " )").split())
    return eval(" ".join({"and": "&", "or": "|"}.get(w, w if w in "()" else f"c['{w}']") for w in e.split()), {"c": c})


def maryland(c):
    return c["D"] | c["income75"] | c["unemp1"] | c["housing"]


def top_share(d, score, b):
    """Weight 0-1 per block group: highest scores first until share b of the municipality's residents is reached."""
    s = d.assign(s=np.asarray(score, float)).sort_values(["muni", "s", "geoid"], ascending=[True, False, True])
    before = s.groupby("muni")["pop"].cumsum() - s["pop"]
    left = b * s.groupby("muni")["pop"].transform("sum") - before
    return (left / s["pop"]).clip(0, 1).reindex(d.index).to_numpy()


def scores(d):
    g = np.select([d.d_share >= .5, d.c_share >= .5, d.b_share >= .5, d.a_share >= .5], [4, 3, 2, 1], 0)
    low = d.lowinc.fillna(0)
    return {"income x canopy shortfall": low * d.short, "Tree Equity Score 2026": -d.tes, "social vulnerability": d.svi.fillna(-1),
            "low income alone": low, "low canopy alone": -d.canopy, "HOLC grade": g * 10 + low}


def curve(d, cols):
    """Chance of being in the least shaded quarter, from public indicators; fitted in design areas."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import SplineTransformer, StandardScaler
    f = make_pipeline(SplineTransformer(5), StandardScaler(), LogisticRegression(max_iter=500))
    return f.fit(d[cols].to_numpy(), d.dark, logisticregression__sample_weight=d["pop"] / d["pop"].mean())


class Boot:
    """Ratios of sums with whole urban areas resampled; same draws for every quantity."""

    def __init__(self, d):
        self.i, self.names = pd.factorize(d.ua)
        self.k = len(self.names)
        self.w = np.random.default_rng(SEED).multinomial(self.k, np.full(self.k, 1 / self.k), DRAWS)

    def sums(self, x):
        t = np.bincount(self.i, np.asarray(x, float), self.k)
        return np.r_[t.sum(), self.w @ t]

    def share(self, sel, base):
        return 100 * self.sums(sel * np.asarray(base)) / self.sums(base)


def ci(x):
    return x[0], *np.percentile(x[1:], [2.5, 97.5])


def design(d):
    d = d[d.design]
    c = clauses(d)
    P, T = d["pop"].to_numpy(float), d.target.to_numpy(float)
    ev = lambda s: (100 * s @ T / T.sum(), 100 * s @ P / P.sum())
    R = pd.DataFrame([(r, len(n), *ev(apply(r, c)), "D" in n) for n, r in rules(list(c))], columns="rule n reach size has_D".split())
    m = ev(maryland(c))
    out = {"maryland_design": m}
    small = R[(R.reach >= m[0])]
    small = small[small["size"] <= small["size"].min() + 2].sort_values(["n", "size"]).iloc[0]
    out["short"] = small.rule
    print("smallest with the same reach", small.to_dict())
    for key, q in (("chosen", R), ("chosen_with_D", R[R.has_D & (R.n > 1)])):
        ok = q[q["size"] <= m[1]]
        best = ok[ok.reach >= ok.reach.max() - 1].sort_values(["n", "reach"], ascending=[True, False]).iloc[0]
        out[key] = best.rule
        print(key, best.to_dict())
    print("Maryland rule: reach %.1f size %.1f" % m, "| rules tried", len(R))
    print(R[R["size"] <= m[1]].nlargest(12, "reach").round(1).to_string(index=False))
    R.round(3).to_csv("tree_law/design_rules.csv", index=False)
    json.dump(out, open("tree_law/chosen.json", "w"), indent=1)


def locked(d, fit, label="locked", save=True):
    ch = json.load(open("tree_law/chosen.json"))
    d = d.reset_index(drop=True)
    c, B, rows = clauses(d), Boot(d), []
    P, T = d["pop"].to_numpy(float), d.target.to_numpy(float)
    add = lambda t, n, q, x: rows.append((t, n, q, *ci(x)))
    md, a, h = maryland(c), apply(ch["chosen"], c), apply(ch["chosen_with_D"], c)
    noD = c["income75"] | c["unemp1"] | c["housing"]
    S = {"Maryland rule": md, "chosen rule": a, "best rule with D": h, "Maryland rule without D": noD, "grade D alone": c["D"], "EPA": c["epa"], "short rule": apply(ch["short"], c)}
    lowinc = d.lowinc.fillna(0)
    for n, s in S.items():
        add("rules", n, "reach", B.share(s, T))
        add("rules", n, "size", B.share(s, P))
    for n, x, y in (("chosen minus Maryland", a, md), ("chosen minus best with D", a, h), ("short minus Maryland", S["short rule"], md), ("Maryland minus without D", md, noD)):
        add("rules", n, "reach", B.share(x, T) - B.share(y, T))
        add("rules", n, "size", B.share(x, P) - B.share(y, P))
    # what the same number of extra residents would bring if drawn at random from those not otherwise eligible
    extra, rest = B.sums((md & ~noD) * P), ~noD
    add("rules", "same number at random", "reach", 100 * extra * B.sums(rest * T) / B.sums(rest * P) / B.sums(T))
    race = lambda s: 100 * B.sums(s * P * d.poc.fillna(0)) / B.sums(s * P)
    for n in ("Maryland rule", "chosen rule", "short rule", "EPA"):
        add("rules", n, "target share of eligible", 100 * B.sums(S[n] * T) / B.sums(S[n] * P))
        add("rules", n, "low-income share of eligible", 100 * B.sums(S[n] * P * lowinc) / B.sums(S[n] * P))
        add("rules", n, "residents of colour among eligible", race(S[n]))
    other = {"target, total shade": d.low_n * (cum_share(d, "tot15") <= .25), "target, hottest quarter": d.low_n * (cum_share(d, "heat") >= .75),
             "target, canopy gap": d.low_n * (d.goal - d.canopy).clip(lower=0)}
    need = lowinc * fit.predict_proba(d[["canopy_rank"]].to_numpy())[:, 1]
    for b in (.1, .2, .3):
        W = {n: top_share(d, s, b) for n, s in (scores(d) | {"expected need": need}).items()} | {"best possible": top_share(d, d.target / d["pop"], b)}
        first = "income x canopy shortfall"
        for n, w in W.items():
            if n != "expected need":
                add(f"top {b:.0%}", f"expected need minus {n}", "reach", B.share(W["expected need"], T) - B.share(w, T))
            add(f"top {b:.0%}", n, "reach", B.share(w, T))
            if n != first:
                add(f"top {b:.0%}", f"score minus {n}", "reach", B.share(W[first], T) - B.share(w, T))
            if b == .2:
                add("top 20%", n, "residents of colour among eligible", 100 * B.sums(w * P * d.poc.fillna(0)) / B.sums(w * P))
                for o, x in other.items():
                    add("top 20%", n, o, B.share(w, x))
    g = np.select([d.d_share >= .5, d.c_share >= .5, d.b_share >= .5, d.a_share >= .5, d[["a_share", "b_share", "c_share", "d_share"]].sum(axis=1) < .5],
                  ["D", "C", "B", "A", "never graded"], "mixed")
    for k in ("D", "C", "B", "A", "mixed", "never graded"):
        add("where target residents live", k, "share", B.share(g == k, T))
        add("where all residents live", k, "share", B.share(g == k, P))
    R = pd.DataFrame(rows, columns="test name quantity estimate lo hi".split())
    if save:
        R.to_csv("tree_law/results.csv", index=False, float_format="%.3f")
    q = R.set_index(["test", "name", "quantity"])
    r1, z1 = q.loc[("rules", "chosen minus Maryland", "reach")], q.loc[("rules", "chosen minus Maryland", "size")]
    r2 = q.loc[("top 20%", "score minus Tree Equity Score 2026", "reach")]
    r3, rnd = q.loc[("rules", "Maryland minus without D", "reach")], q.loc[("rules", "same number at random", "reach")]
    s1, sz = q.loc[("rules", "short minus Maryland", "reach")], q.loc[("rules", "short minus Maryland", "size")]
    rivals = [n for n in scores(d)]
    ok2 = [s1.estimate >= -3 and sz.estimate <= -20 and sz.hi < 0,
           all(q.loc[("top 20%", f"expected need minus {n}", "reach")].lo > 0 for n in rivals)]
    ok = [r1.estimate >= 10 and r1.lo > 0 and z1.estimate <= 1, r2.lo > 0, r3.estimate < 3 or r3.estimate <= rnd.estimate]
    print(f"\n== {label}: {len(d)} block groups, {d.muni.nunique()} municipalities, {d.ua.nunique()} urban areas, {P.sum() / 1e6:.1f} m residents, "
          f"{T.sum() / 1e6:.2f} m target\ntests 1-3:", *map(bool, ok), "| 1b, 2b:", *map(bool, ok2))
    return R


if __name__ == "__main__":
    D = load()
    if sys.argv[1] == "design":
        design(D)
    else:
        from sklearn.metrics import roc_auc_score
        a, b = D[D.design], D[~D.design]
        print(locked(b, curve(a, ["canopy_rank"])).round(1).to_string(index=False))
        G = ["a_share", "b_share", "c_share", "d_share"]
        for n, k in (("canopy rank", ["canopy_rank"]), ("canopy rank and grades", ["canopy_rank"] + G), ("grades only", G)):
            print(f"area under the curve, {n}: {roc_auc_score(b.dark, curve(a, k).predict_proba(b[k].to_numpy())[:, 1], sample_weight=b['pop']):.3f}")
