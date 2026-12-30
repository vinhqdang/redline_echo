"""Write refs.bib from the DOI registry, so that no entry is typed by hand. Items without a DOI are in other.bib."""
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DOIS = {
    "rdrobust": "10.3982/ECTA11757", "rddensity": "10.1080/01621459.2019.1635480", "locke2021": "10.1038/s42949-021-00022-0", "hoffman2020": "10.3390/cli8010012", "nardone2021": "10.1289/EHP7495", "namin2020": "10.1016/j.socscimed.2019.112758",
    "nowak2022": "10.1016/j.landurbplan.2022.104370", "burghardt2023": "10.1002/ecy.3881", "walker2024green": "10.1177/26349825241254127", "walker2024cov": "10.1016/j.landurbplan.2024.105019",
    "markley2024": "10.1177/00420980231182336", "mallach2024": "10.1080/10511482.2024.2321226", "fishback2024": "10.1016/j.jue.2022.103462", "aaronson2021": "10.1257/pol.20190414",
    "hillier2003": "10.1177/0096144203029004002", "ajibade2026": "10.1073/pnas.2422760122", "swope2022": "10.1007/s11524-022-00665-z", "gallo2026": "10.1002/fee.70056",
    "freedman2026": "10.1177/08912424261480670", "fulton2025": "10.48044/jauf.2025.020", "mcdonald2021": "10.1371/journal.pone.0249715",
    "ziter2019": "10.1073/pnas.1817561116", "middel2016": "10.1007/s00484-016-1172-5", "turner2023": "10.1038/d41586-023-02311-3", "turner2026": "10.21203/rs.3.rs-10298361/v1",
    "athey2021": "10.3982/ECTA15732", "kitagawa2018": "10.3982/ECTA13288", "kleinberg2015": "10.1257/aer.p20151023", "grove2018": "10.1080/24694452.2017.1365585",
    "roman2018": "10.1016/j.ufug.2018.03.004", "winling2021": "10.1093/jahist/jaab066", "stuhlmacher2026": "10.1016/j.landurbplan.2025.105576", "minano2025": "10.2139/ssrn.5209954",
    "flanagan2011": "10.2202/1547-7355.1792", "salazar2024": "10.1038/s44284-024-00076-y", "robertson2023": "10.1080/10511482.2022.2026994", "walter2026": "10.1016/j.ufug.2026.129288",
    "watkins2017": "10.1177/0013916516636423", "malatesta2025": "10.1016/j.ufug.2025.128679",
    "locke2016": "10.1007/s12061-014-9131-1", "danford2014": "10.15365/1932-7048.1123", "chen2025": "10.1016/j.ufug.2025.129039", "turek2020": "10.1371/journal.pone.0240841", "huynh2024": "10.1038/s42256-024-00793-y",
    "batey2008": "10.1007/s12061-008-9007-3", "seguin2011": "10.1007/s12061-011-9068-6", "bell2022": "10.1007/s12061-021-09423-1", "williamson2016": "10.1007/s12061-015-9163-1"}

# year of the printed issue where the registry gives the online year
YEAR = {"burghardt2023": 2023, "grove2018": 2018, "robertson2023": 2023, "watkins2017": 2017, "markley2024": 2024, "locke2016": 2016, "walker2024green": 2026, "bell2022": 2022, "williamson2016": 2016}



def article_number(d):
    """The registry's BibTeX leaves out article numbers, its JSON has them."""
    for i in range(8):
        try:
            r = urllib.request.Request("https://api.crossref.org/works/" + d, headers={"User-Agent": "python-client/1.0"})
            m = json.load(urllib.request.urlopen(r, timeout=12))["message"]
            return m.get("article-number", "")
        except Exception:
            time.sleep(1 + i)
    return ""


def fetch(kd):
    k, d = kd
    for i in range(8):
        try:
            r = urllib.request.Request("https://doi.org/" + d, headers={"User-Agent": "python-client/1.0", "Accept": "application/x-bibtex"})
            t = urllib.request.urlopen(r, timeout=12).read().decode()
            break
        except Exception:
            t = ""
            time.sleep(1 + i)
    if not t:
        print("missing", k, d)
        return ""
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"@(\w+)\{[^,]*,", lambda m: f"@{m[1]}{{{k},", t.strip(), count=1)
    t = re.sub(r"<[^>]+>", "", t).replace("&amp;", "\\&").replace("’", "'")
    t = re.sub(r"(?<![a-z])title=\{(.*?)\}, ", lambda m: "title={{" + re.sub(r"\s+", " ", m[1]) + "}}, ", t, count=1)  # keep capitals
    t = t.replace(": Robust Nonparametric Confidence Intervals}}", "}}")
    if k in YEAR:
        t = re.sub(r"year=\{\d+\}", f"year={{{YEAR[k]}}}", t)
    t = re.sub(r",? month=\w+", "", t).replace("author={Grove, Morgan", "author={Grove, J. Morgan")
    if "pages={" not in t:
        n = article_number(d)
        t = re.sub(r"\s*\}\s*$", f", pages={{{n}}} }}", t) if n else t
    if k == "turner2026":
        t = re.sub(r"\s*\}\s*$", ", journal={Research Square (preprint)} }", t)
    if k == "flanagan2011":
        t = re.sub(r"pages=\{[^}]*\}", "pages={Article 3}", t)
    return re.sub(r"\s(url|abstract)=\{[^}]*\},?", "", t, flags=re.I)


with ThreadPoolExecutor(3) as ex:
    out = [t for t in ex.map(fetch, DOIS.items()) if t]
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refs.bib"), "w").write("\n\n".join(out) + "\n")
print(len(out), "entries of", len(DOIS))
