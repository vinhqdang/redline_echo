"""How much the choice of rules depends on the draw of design areas: 500 other draws, choice repeated each time. Writes tree_law/splits.csv."""
import numpy as np
import pandas as pd

from analyse import apply, clauses, load, maryland, rules

d = load()
c, P, T = clauses(d), d["pop"].to_numpy(float), d.target.to_numpy(float)
u, un = pd.factorize(d.ua)
N = list(rules(list(c)))
M = np.array([apply(r, c) for _, r in N] + [maryland(c)])
by = lambda x: np.array([np.bincount(u, m * x, len(un)) for m in M])  # rule x urban area
pp, tt, p, t = by(P), by(T), np.bincount(u, P), np.bincount(u, T)
n = np.array([len(a) for a, _ in N])
order = np.argsort(-p)
r, out = np.random.default_rng(1), []
for _ in range(500):
    k = np.zeros(len(un), bool)
    for i in range(0, len(un), 2):
        k[r.choice(order[i:i + 2])] = True
    R, S = 100 * tt[:, k].sum(1) / t[k].sum(), 100 * pp[:, k].sum(1) / p[k].sum()
    r2, s2 = 100 * tt[:, ~k].sum(1) / t[~k].sum(), 100 * pp[:, ~k].sum(1) / p[~k].sum()
    a, b = R[:-1], S[:-1]
    ok = np.where(b <= S[-1])[0]
    ok = ok[a[ok] >= a[ok].max() - 1]
    w = ok[np.lexsort((-a[ok], n[ok]))[0]]
    q = np.where(a >= R[-1])[0]
    q = q[b[q] <= b[q].min() + 2]
    s = q[np.lexsort((b[q], n[q]))[0]]
    out.append((N[w][1], r2[w] - r2[-1], s2[w] - s2[-1], N[s][1], r2[s] - r2[-1], s2[s] - s2[-1]))
o = pd.DataFrame(out, columns="chosen chosen_reach chosen_size short short_reach short_size".split())
o.to_csv("tree_law/splits.csv", index=False, float_format="%.2f")
print(o.describe().round(1))
print("chosen: at least 10 points more, at most 1 point larger", ((o.chosen_reach >= 10) & (o.chosen_size <= 1)).mean(), "| more at all", (o.chosen_reach > 0).mean())
print("short: no more than 3 points lower, at least 20 smaller", ((o.short_reach >= -3) & (o.short_size <= -20)).mean())
print("with a tree clause", o.chosen.str.contains("canopy").mean(), o.short.str.contains("canopy").mean(), "| with D", o.chosen.str.contains(r"\bC?D\b").mean(), o.short.str.contains(r"\bC?D\b").mean())
print(o.chosen.value_counts().head(4), o.short.value_counts().head(4))
