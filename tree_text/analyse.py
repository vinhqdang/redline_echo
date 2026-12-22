"""Main test, decision rule and extra checks from PLAN.md. Writes tree_text/results.csv."""
import numpy as np
import pandas as pd
from scipy import stats

TEXT = ["age", "loginc", "improved", "logwords"]
MAPS = ["slope", "relief", "logcentre", "logha"]
ALL = TEXT + MAPS


def fit(d, x, controls, y="canopy"):
    d = d.dropna(subset=[y, x] + controls)
    Z = d[[y, x] + controls].astype(float)
    Z = (Z - Z.groupby(d.fe).transform("mean")).to_numpy()      # city-by-grade fixed effects
    X, Y = Z[:, 1:], Z[:, 0]
    B = np.linalg.pinv(X.T @ X)
    b = B @ X.T @ Y
    e = Y - X @ b
    cl = d.place.astype("category").cat.codes.to_numpy()
    n, G = len(d), cl.max() + 1
    S = np.zeros((G, X.shape[1]))
    np.add.at(S, cl, X * e[:, None])
    k = X.shape[1] + d.fe.nunique()
    V = B @ (S.T @ S) @ B * G / (G - 1) * (n - 1) / (n - k)
    h = stats.t.ppf(.975, G - 1) * V[0, 0] ** .5
    # groups holding both kinds of area identify the estimate
    both = d.groupby("fe")[x].transform("nunique") > 1
    return dict(estimate=b[0], lo=b[0] - h, hi=b[0] + h, areas=n, cities=G, exposed=int((d[x] == 1).sum()),
                exposed_used=int(((d[x] == 1) & both).sum()))


d = pd.read_csv("tree_text/areas.csv", dtype={"label": str})
d["place"] = d.state + "|" + d.city
d["fe"] = d.place + "|" + d.grade
d["tree"], d["treeless"], d["landscape"] = (d.code == 1).astype(int), (d.code == 3).astype(int), (d.code == 2).astype(int)
d["loginc"], d["logwords"] = np.log(d.income), np.log(d.words.clip(lower=1))
d["logcentre"], d["logha"] = np.log(d.centre_km.clip(lower=.1)), np.log(d.ha)
fresh, old = d[d.layout == "older"], d[d.layout == "1937"]
runs = [("MAIN all forms, controls", d, "tree", ALL), ("RULE 2 fresh set, controls", fresh, "tree", ALL),
        ("1937 set, controls", old, "tree", ALL), ("all, fixed effects only", d, "tree", []),
        ("fresh, fixed effects only", fresh, "tree", []), ("1937, fixed effects only", old, "tree", []),
        ("all, form controls", d, "tree", TEXT), ("all, map controls", d, "tree", MAPS),
        ("grades A-B", d[d.grade.isin(["A", "B"])], "tree", ALL), ("grades C-D", d[d.grade.isin(["C", "D"])], "tree", ALL),
        ("improved >= 60%", d[d.improved >= 60], "tree", ALL), ("form says few or no trees", d, "treeless", ALL),
        ("landscaping only", d, "landscape", ALL), ("placebo: schools", d, "school", ALL)]
R = pd.DataFrame([dict(test=n, **fit(s, x, c)) for n, s, x, c in runs])
R.to_csv("tree_text/results.csv", index=False, float_format="%.4f")
print(R.round(2).to_string(index=False))
m, f = R.iloc[0], R.iloc[1]
r1, r2 = m.estimate >= 2 and m.lo > 0, f.estimate >= 2
print(f"\nrule 1 (all: at least 2 points, interval excludes zero): {r1}\nrule 2 (fresh set: at least 2 points): {r2}\ncontinue: {r1 and r2}")
print("\nraw canopy by grade and code\n", d.pivot_table(index="grade", columns="code", values="canopy", aggfunc=["mean", "count"]).round(1).to_string())
