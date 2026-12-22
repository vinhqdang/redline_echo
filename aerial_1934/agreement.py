"""Agreement between two labelling passes. T tree, B building, O open; lower case = unsure."""
import pathlib
import numpy as np
import pandas as pd


def kappa(x, y):
    po = (x == y).mean()
    pe = sum((x == c).mean() * (y == c).mean() for c in set(x) | set(y))
    return (po - pe) / (1 - pe)


for name in ("connecticut_1934", "milwaukee_1937"):
    d = pd.read_csv(pathlib.Path(__file__).parent / f"labels_{name}.csv")
    a, b = d.pass1.str.upper().values, d.pass2.str.upper().values
    t, u = a == "T", b == "T"
    draws = np.random.default_rng(0).integers(0, len(d), (2000, len(d)))
    lo, hi = np.percentile([kappa(t[i], u[i]) for i in draws], [2.5, 97.5])
    print(f"{name}: agree {(a == b).mean():.2f}, kappa {kappa(a, b):.2f}, "
          f"tree kappa {kappa(t, u):.2f} [{lo:.2f}, {hi:.2f}]")
    d["unsure1"], d["unsure2"], d["disagree"] = d.pass1.str.islower(), d.pass2.str.islower(), a != b
    print(d.groupby("grade")[["unsure1", "unsure2", "disagree"]].mean().round(2), "\n")
