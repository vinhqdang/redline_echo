"""Regression discontinuity, full output: md_program/rd_full.csv, md_program/rd_density.csv and paper/figs/rd.pdf.

Sample construction mirrors discontinuities() in md_program/analyse.py line for line. Estimation uses rdbwselect
(clustered on geoid) for h, b = 1.5h, rdrobust clustered on geoid, default kernel and polynomial order.
Run from anywhere: paths are resolved from the repository root.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from rdrobust import rdbwselect, rdrobust  # noqa: E402
from rddensity import rddensity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "md_program"))
import analyse  # noqa: E402  (reuses S_INC and the reference discontinuities() for a check)

S_INC = analyse.S_INC
BLUE, INK = "#257de0", "#191919"
EXPECT = {"any": (12.8, -1.9, 28.3), "raw": (2.9, -5.8, 11.2)}


def state_unemployment():
    """Same construction as the __main__ block of analyse.py."""
    a = pd.read_csv("data/md_program/acs19_b23025.dat", sep="|").set_index("GEO_ID").loc["0400000US24"]
    return round(100 * a.B23025_E005 / a.B23025_E003, 1)


def build(ue):
    """Returns the tract table and the three samples, with run and side as in analyse.discontinuities()."""
    t = pd.read_csv("md_program/tracts.csv", dtype={"geoid": str}, keep_default_na=True)
    t = t[(t["pop"] > 0) & t.income.notna() & t.unemp.notna()].copy()
    line = .75 * S_INC
    lo_inc, hi_u = t.income <= line, t.unemp.round(1) > ue
    k = 1000 / t["pop"]
    t["any"] = 100. * (t.sites > 0)
    t["raw"], t["sraw"] = t.trees * k, t.sites * k
    t["dens"] = np.log(t["pop"] / t.area_km2)
    sd_inc, sd_u = t.income.std(), t.unemp.std()
    a = t[~hi_u & (t.redlined != 1)].assign(run=lambda d: (line - d.income) / sd_inc, side="income")
    b = t[~lo_inc & (t.redlined != 1)].assign(run=lambda d: (d.unemp - ue - .05) / sd_u, side="unemployment")
    s = pd.concat([a, b], ignore_index=True)
    return t, {"pooled": s, "income": a, "unemployment": b}, sd_inc, sd_u


def outcome(q, name):
    """Covariate shares are multiplied by 100; heat is a temperature difference and dens is log density."""
    if name in ("canopy", "lowinc", "poc"):
        return 100. * q[name]
    return q[name]


def fit(rows, q, sample, label, y, h=None, mult=1.0):
    h0 = h if h is not None else float(rdbwselect(q[y], q.run, cluster=q.geoid).bws.iloc[0, 0])
    hh = h0 * mult
    r = rdrobust(q[y], q.run, h=hh, b=hh * 1.5, cluster=q.geoid)
    rows.append(dict(sample=sample, outcome=label, estimate=r.coef.iloc[0, 0], lo=r.ci.iloc[2, 0], hi=r.ci.iloc[2, 1],
                     p=r.pv.iloc[2, 0], h=hh, n_left=int(r.N_h[0]), n_right=int(r.N_h[1]),
                     N_left=int(r.N[0]), N_right=int(r.N[1])))
    return h0


def main():
    ue = state_unemployment()
    print("state unemployment", ue)
    analyse.STATE_U = ue
    t, S, sd_inc, sd_u = build(ue)

    # Reproduction check against analyse.discontinuities(), which is run unchanged.
    analyse.OUT.clear()
    analyse.discontinuities()
    ref = {r[1]: r[2] for r in analyse.OUT if r[0] == "jump, both tests"}
    rows, dens_rows = [], []
    for sample, q in S.items():
        q = q[q.run.notna()]
        h_any = None
        for y in ("any", "raw", "sraw", "canopy", "lowinc", "poc", "heat", "dens"):
            qq = q.assign(_y=outcome(q, y))
            qq = qq[qq._y.notna()]
            h0 = fit(rows, qq, sample, y, "_y")
            rows[-1]["outcome"] = y
            if y == "any":
                h_any = h0
        qa = q.assign(_y=q["any"])
        for mult in (0.5, 2.0):
            fit(rows, qa, sample, "any_x%g" % mult, "_y", h=h_any, mult=mult)
            rows[-1]["outcome"] = "any_x%g" % mult
        fit(rows, qa[qa.run.abs() >= .05], sample, "any_donut", "_y")
        rows[-1]["outcome"] = "any_donut"
        res = rddensity(q.run.to_numpy(float), c=0)
        dens_rows.append(dict(sample=sample, T=res.test["t_jk"], p=res.test["p_jk"],
                              n_left=int(res.n["left"]), n_right=int(res.n["right"])))

    out = pd.DataFrame(rows)[["sample", "outcome", "estimate", "lo", "hi", "p", "h", "n_left", "n_right", "N_left", "N_right"]]
    dens = pd.DataFrame(dens_rows)[["sample", "T", "p", "n_left", "n_right"]]
    out.to_csv("md_program/rd_full.csv", index=False, float_format="%.4f")
    dens.to_csv("md_program/rd_density.csv", index=False, float_format="%.4f")
    print(out.to_string(index=False))
    print(dens.to_string(index=False))

    # Reproduction check: pooled "any" and "raw" against the reference run and the expected values.
    got = {r["outcome"]: r for r in rows if r["sample"] == "pooled"}
    print("\nCHECK pooled sample:")
    for y, lab in (("any", "any program planting, points"), ("raw", "trees per 1,000")):
        g = got[y]
        print(f"  {y}: this script {g['estimate']:.3f} [{g['lo']:.3f}, {g['hi']:.3f}] | analyse.py {ref[lab]:.3f} | "
              f"expected {EXPECT[y][0]} [{EXPECT[y][1]}, {EXPECT[y][2]}]")

    figure(S, sd_inc, sd_u, rows)


def figure(S, sd_inc, sd_u, rows):
    """Binned means (20 quantile bins per side within +-2 SD), linear fits within each sample's h."""
    plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.8))
    panels = [("income", sd_inc / 1000, "Thousand dollars below the income line", "Income test"),
              ("unemployment", sd_u, "Percentage points above the state rate", "Unemployment test")]
    for ax, (sample, scale, xlab, title) in zip(axes, panels):
        q = S[sample]
        q = q[q["any"].notna()]
        h = next(r["h"] for r in rows if r["sample"] == sample and r["outcome"] == "any")
        for side, m in (("left", q.run < 0), ("right", q.run >= 0)):
            win = q[m & (q.run.abs() <= 2)]
            bins = pd.qcut(win.run, 20, duplicates="drop")
            g = win.groupby(bins, observed=True).agg(x=("run", "mean"), y=("any", "mean"))
            ax.scatter(g.x * scale, g.y, s=10, color=BLUE, zorder=3, linewidths=0)
            near = q[m & (q.run.abs() < h)]
            c = np.polyfit(near.run * scale, near["any"], 1)
            xs = np.array([0, h * scale]) if side == "right" else np.array([-h * scale, 0])
            ax.plot(xs, np.polyval(c, xs), color=INK, lw=1.2)
        ax.axvline(0, color=INK, lw=0.8, ls="--")
        ax.set_title(title)
        ax.set_xlabel(xlab)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Tracts with a program planting, %")
    fig.tight_layout()
    os.makedirs("paper/figs", exist_ok=True)
    fig.savefig("paper/figs/rd.pdf")
    print("wrote paper/figs/rd.pdf")


if __name__ == "__main__":
    main()
