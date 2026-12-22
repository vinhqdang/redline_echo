"""Tabulate 1937-layout and older-layout HOLC forms: controls, text length and tree-word matches.

Writes data/tree_text/forms.csv and data/tree_text/matches.csv (for hand coding; codes are in tree_text/hand_codes.csv). Run from the repo root.
"""
import json
import os
import re

import numpy as np
import pandas as pd

TREE = re.compile(r"\b(trees?|treeless|wooded|woods|woodland|woodsy|timber\w*|shade[ds]?|shady|forest\w*|landscap\w+|foliage"
                  r"|oaks?|elms?|pines?|maples?|groves?|orchards?)\b", re.I)


def flat(x):
    if isinstance(x, dict):
        return " | ".join(s for s in map(flat, x.values()) if s)
    if isinstance(x, list):
        return " | ".join(s for s in map(flat, x) if s)
    return str(x or "").strip()


def layout(a):
    if not isinstance(a, dict) or not isinstance(a.get("1"), dict):
        return None
    if "15" in a and "1" in a["1"]:
        return "older"
    if isinstance(a["1"].get("a"), str) and "9" not in a:
        return "1937"
    return None


def mean_num(x, top):
    n = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", str(x or ""))]
    n = [v for v in n if v <= top][:2]
    return np.mean(n) if n else np.nan


WORDS = {w: str(i) for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
WORDS.update({"fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50"})


def age_num(x):
    """Mean age; ages written as words are read too."""
    return mean_num(re.sub(r"[a-z]+", lambda m: WORDS.get(m.group(), m.group()), str(x or "").lower()), 120)


def share_num(x):
    """First share on the line, or the middle of a range ("60-70"); later figures describe something else."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*%?\s*(?:-|to)\s*(\d+(?:\.\d+)?)", str(x or ""))
    if m and float(m[1]) < float(m[2]) <= 100:
        return (float(m[1]) + float(m[2])) / 2
    m = re.search(r"\d+(?:\.\d+)?", str(x or ""))
    return float(m[0]) if m and float(m[0]) <= 100 else np.nan


def income(x):
    n = [float(v.replace(",", "")) * (1000 if m else 1)
         for v, m in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(M\b)?", str(x or "")) if v.strip(",")]
    n = [v for v in n if v > 0]
    if len(n) > 1 and n[0] < 100 <= n[1]:      # "3-5000"
        n[0] *= 1000
    if len(n) > 1 and n[0] < 100 and n[1] < 100 and "M" in str(x):      # "2-10 M"
        n[0] *= 1000
    n = [v for v in n if 300 <= v <= 100000]
    return np.mean(n[:2]) if n else np.nan


def g(a, *k):
    for i in k:
        a = a.get(i) if isinstance(a, dict) else None
    return flat(a)


if __name__ == "__main__":
    os.makedirs("data/tree_text", exist_ok=True)
    rows = []
    for (st, city), _, _, forms in json.load(open("data/holc_forms/ads_all.json")):
        for lab, v in (forms or {}).items():
            a = v.get("areaDesc") if isinstance(v, dict) else None
            t = layout(a)
            if t is None:
                continue
            if t == "older":
                age, inc, imp = g(a, "6", "c"), g(a, "5", "b"), g(a, "8", "a")
                text = " | ".join(g(a, k) for k in ("2", "3", "4", "14"))
                name = g(a, "1", "1")
            else:
                age, inc, imp = g(a, "3", "c", "1"), g(a, "2", "b"), g(a, "1", "d")
                text = " | ".join([g(a, "1", "a"), g(a, "1", "b"), g(a, "1", "c"), g(a, "5")])
                name = ""
            rows.append(dict(state=st, city=city, label=str(lab).strip(), layout=t, age=age_num(age), income=income(inc),
                             improved=share_num(imp), words=len(re.findall(r"[A-Za-z]+", text)), name=name,
                             school=int(bool(re.search(r"\bschool", text, re.I))), match=int(bool(TREE.search(text))), text=text))
    d = pd.DataFrame(rows)
    d.to_csv("data/tree_text/forms.csv", index=False)
    m = d[d.match == 1].reset_index(drop=True)
    m[["state", "city", "label", "layout", "text"]].to_csv("data/tree_text/matches.csv", index=False)
    print(d.groupby("layout")[["age", "income", "improved", "words"]].agg(["count", "median"]).to_string())
    print("matches", m.groupby("layout").size().to_dict(), "forms", len(d))
