"""Black share per area from the 1937-type HOLC form."""
import json
import re

black = {}
for k, _, _, forms in json.load(open("data/holc_forms/ads_all.json")):
    for lab, v in (forms.items() if isinstance(forms, dict) else ()):
        t = ((v.get("areaDesc") or {}).get("2") or {}) if isinstance(v, dict) else {}
        t = t.get("d") if isinstance(t, dict) else None
        if isinstance(t, dict):
            m = re.search(r"\d+(\.\d+)?", str(t.get("2")))
            no = re.match(r"\s*(no|0)", str(t.get("1")), re.I)
            black[k[0], k[1], lab] = float(m[0]) if m else (0.0 if no else float("nan"))
