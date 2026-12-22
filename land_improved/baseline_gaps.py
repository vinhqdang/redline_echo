"""Exploratory, after the balance test failed: how many pairs match at baseline, and building-age gaps at all borders."""
import pandas as pd
from scipy import stats

s = pd.read_csv("land_improved/balance_sides.csv")
w = s.pivot(index=["pair", "state", "city", "hi", "lo"], columns="side", values=["age", "black_pct", "rail_m", "improved"])
w = w[w.improved.max(axis=1) <= 50]
gap = (w["age"]["lo"] - w["age"]["hi"]).abs()
same = (gap <= 3) & (w.black_pct.lo == w.black_pct.hi)
for p in ("BC", "CD"):
    print(p, "pairs with age known", gap.loc[p].notna().sum(), "| age gap <= 3 years", (gap.loc[p] <= 3).sum(), "| and same Black share", same.loc[p].sum())

F = pd.read_csv("land_improved/improved.csv").set_index(["state", "city", "label"]).age
P = pd.read_csv("land_improved/pairs.csv")
P["hi_age"] = [F.get((r.state, r.city, r.hi)) for r in P.itertuples()]
P["lo_age"] = [F.get((r.state, r.city, r.lo)) for r in P.itertuples()]
P["gap"] = P.lo_age - P.hi_age
for p, g in P.dropna(subset=["gap"]).groupby("pair"):
    c = g.groupby(["state", "city"]).gap.mean()
    print(f"{p}: {len(g)} borders, {len(c)} cities, upper side {g.hi_age.mean():.1f} y, lower side older by {g.gap.mean():.1f} y, "
          f"older in {(g.gap > 0).mean():.0%}, city-mean p={stats.ttest_1samp(c, 0).pvalue:.1e}")
