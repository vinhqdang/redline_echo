"""Pre-registered models for the Los Angeles precinct pilot (see la_votes/PLAN.md).

Run from the repository root after build.py:  python3 la_votes/analyse.py

Models (all include municipality fixed effects; WLS weighted by total ballots cast; SEs clustered on 5 km cells):
- M1: outcome ~ canopy (per 10 points)
- M2: M1 + controls                                  (main estimate)
- M3: outcome ~ nuisance + grade FE, without and with controls
- M4: canopy (per 10 points) ~ nuisance + grade FE, without and with controls
Samples: complete cases on every variable used in that year's models (same precincts across models).
"""

import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

D = "data/la_votes"
OUT = "la_votes"
CONTROLS = ["logmed_inc", "sh_black", "sh_hisp", "sh_asian", "sh_bach", "sh_65p", "sh_owner",
            "log_density", "sh_1unit_det", "clinton2p"]
OUTCOMES = {
    2016: ["diff_pts", "A_share_pts", "M_share_pts"],
    2018: ["W_share_pts"],
}
LABEL = {"diff_pts": "A minus M (main)", "A_share_pts": "Measure A yes", "M_share_pts": "Measure M yes",
         "W_share_pts": "Measure W yes", "canopy10": "canopy (per 10 pts), as outcome"}


def fit(df, y, xs, grade=False):
    """WLS with municipality FE (and grade FE if requested). Returns coefficient rows for non-FE terms."""
    cols = {"const": np.ones(len(df)), **{x: df[x].to_numpy(float) for x in xs}}
    if grade:
        g = pd.get_dummies(df["grade"], prefix="grade", drop_first=True, dtype=float)
        cols.update({k: g[k].to_numpy() for k in g.columns})
    m = pd.get_dummies(df["muni"], prefix="muni", drop_first=True, dtype=float)
    cols.update({k: m[k].to_numpy() for k in m.columns})
    X = pd.DataFrame(cols, index=df.index)
    codes = pd.factorize(df["cell5km"])[0]
    res = sm.WLS(df[y].to_numpy(float), X.to_numpy(), weights=df["ballots"].to_numpy(float)).fit(
        cov_type="cluster", cov_kwds={"groups": codes})
    ci = res.conf_int()
    rows = []
    for i, name in enumerate(X.columns):
        if name.startswith("muni_") or name.startswith("grade_") or name == "const":
            continue
        rows.append(dict(term=name, estimate=res.params[i], ci_low=ci[i, 0], ci_high=ci[i, 1],
                         p_value=res.pvalues[i]))
    return pd.DataFrame(rows), len(df), len(np.unique(codes))


def load(year):
    d = pd.read_csv(f"{OUT}/precincts_{year}.csv", dtype={"pid": str})
    d["nuisance_terms"] = d["nuisance_terms"].fillna("")
    d["canopy10"] = d["canopy_pct"] / 10
    need = OUTCOMES[year] + ["canopy10", "nuisance", "grade", "muni", "ballots", "cell5km"] + CONTROLS
    print(f"\n{year} precincts in build output: {len(d)}")
    miss = d[need].isna().sum()
    print("missing by variable (of the sampled precincts):")
    print(miss[miss > 0].to_string() if (miss > 0).any() else "  none")
    cc = d.dropna(subset=need).copy()
    print(f"complete cases used in {year} models: {len(cc)}  (dropped {len(d) - len(cc)})")
    return cc


def validation():
    p = f"{OUT}/hand_labels.csv"
    if not os.path.exists(p):
        return "missing", None
    hc = pd.read_csv(p)
    h = pd.to_numeric(hc["nuisance_hand"], errors="coerce")
    if h.isna().any() or len(hc) != 60:
        return "pending", None
    a = hc["nuisance_auto"].astype(int)
    h = h.astype(int)
    agree = float((a == h).mean())
    pe = sum(float((a == k).mean()) * float((h == k).mean()) for k in (0, 1))
    kappa = (agree - pe) / (1 - pe) if pe < 1 else np.nan
    ok = agree >= 0.90 and kappa >= 0.60
    return ("passed" if ok else "failed"), dict(agreement=agree, kappa=kappa, n=len(hc))


def main():
    print("Measure W outcome, Measure A and M outcomes are in points (share x 100).")
    status, val = validation()
    print("\nNuisance coding validation (60 forms, hand reading):", status, val or "")

    rows = []
    samples = {}
    for year in (2016, 2018):
        cc = load(year)
        samples[year] = cc
        for y in OUTCOMES[year]:
            for model, xs, grade in [("M1", ["canopy10"], False), ("M2", ["canopy10"] + CONTROLS, False),
                                     ("M3a", ["nuisance"], True), ("M3b", ["nuisance"] + CONTROLS, True)]:
                r, n, k = fit(cc, y, xs, grade)
                r.insert(0, "model", model)
                r.insert(0, "outcome", y)
                r.insert(0, "year", year)
                r["n_precincts"], r["n_clusters"] = n, k
                rows.append(r)
        for model, xs in [("M4a", ["nuisance"]), ("M4b", ["nuisance"] + CONTROLS)]:
            r, n, k = fit(cc, "canopy10", xs, True)
            r.insert(0, "model", model)
            r.insert(0, "outcome", "canopy10")
            r.insert(0, "year", year)
            r["n_precincts"], r["n_clusters"] = n, k
            rows.append(r)

    R = pd.concat(rows, ignore_index=True)
    R.to_csv(f"{OUT}/results.csv", index=False, float_format="%.6g")

    show = R[R.term.isin(["canopy10", "nuisance"])].copy()
    print("\nRESULTS (estimate and 95% CI; canopy per 10 points; outcomes in points of vote share)")
    print(f"{'year':<5}{'outcome':<14}{'model':<6}{'term':<10}{'estimate':>10}{'CI low':>10}{'CI high':>10}"
          f"{'n prec':>8}{'n clust':>8}")
    for r in show.itertuples():
        print(f"{r.year:<5}{r.outcome:<14}{r.model:<6}{r.term:<10}{r.estimate:>10.3f}{r.ci_low:>10.3f}"
              f"{r.ci_high:>10.3f}{r.n_precincts:>8}{r.n_clusters:>8}")

    def pick(year, outcome, model, term):
        s = R[(R.year == year) & (R.outcome == outcome) & (R.model == model) & (R.term == term)]
        return s.iloc[0]

    # ----- voting part decision rule (PLAN.md)
    main_row = pick(2016, "diff_pts", "M2", "canopy10")
    w_row = pick(2018, "W_share_pts", "M2", "canopy10")
    c1 = (main_row.ci_low > 0) or (main_row.ci_high < 0)
    c2 = abs(main_row.estimate) >= 1
    c3 = np.sign(w_row.estimate) == np.sign(main_row.estimate)
    m_row = pick(2016, "M_share_pts", "M2", "canopy10")
    a_row = pick(2016, "A_share_pts", "M2", "canopy10")
    print("\nVOTING PART (main: M2, A minus M, canopy per 10 points)")
    print(f"  estimate {main_row.estimate:.3f}, 95% CI [{main_row.ci_low:.3f}, {main_row.ci_high:.3f}]")
    print(f"  (a) CI excludes zero: {c1}")
    print(f"  (b) |estimate| >= 1 point: {c2}")
    print(f"  (c) Measure W (2018, M2) same sign: {c3}  (W estimate {w_row.estimate:.3f}, "
          f"CI [{w_row.ci_low:.3f}, {w_row.ci_high:.3f}])")
    print(f"  stop check: canopy on Measure A (M2) {a_row.estimate:.3f}; on Measure M (M2) {m_row.estimate:.3f}")
    cont = c1 and c2 and c3
    print(f"  voting part continues: {cont}")

    # ----- 1930s part decision rule
    print("\n1930s PART (nuisance with controls)")
    nuis = [pick(2016, "diff_pts", "M3b", "nuisance"), pick(2016, "canopy10", "M4b", "nuisance")]
    for r in nuis:
        print(f"  {r.outcome} {r.model}: estimate {r.estimate:.3f}, 95% CI [{r.ci_low:.3f}, {r.ci_high:.3f}]")
    excl = any((r.ci_low > 0) or (r.ci_high < 0) for r in nuis)
    print(f"  CI excludes zero in M3b or M4b: {excl}")
    if status == "passed":
        print(f"  nuisance coding passed validation (agreement {val['agreement']:.1%}, kappa {val['kappa']:.2f})")
        print(f"  1930s part continues: {excl}")
    else:
        print(f"  nuisance coding validation status: {status}. The 1930s decision is PROVISIONAL and cannot "
              f"be taken until the 60-form hand reading is recorded in {OUT}/hand_labels.csv (column nuisance_hand) "
              f"and agreement >= 90% and kappa >= 0.6.")
    # ----- extra check, not in PLAN.md: occupations and the Pacific Electric line no longer count as a nuisance
    print("\nEXTRA CHECK (not in PLAN.md): stricter nuisance coding, with controls")
    for year, y, model in [(2016, "diff_pts", "M3b"), (2016, "canopy10", "M4b"), (2018, "W_share_pts", "M3b")]:
        cc = samples[year]
        r, n, k = fit(cc, y, ["nuisance_strict"] + CONTROLS, True)
        q = r[r.term == "nuisance_strict"].iloc[0]
        print(f"  {year} {y} {model}: estimate {q.estimate:.3f}, 95% CI [{q.ci_low:.3f}, {q.ci_high:.3f}] "
              f"(n {n}, nuisance recorded in {int(cc.nuisance_strict.sum())})")

    print(f"\nWrote {OUT}/results.csv ({len(R)} rows)")


if __name__ == "__main__":
    main()
