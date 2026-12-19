"""Download the FAA airworthiness directives for the engines fitted to Boeing 737s (Federal Register, free, no key).

  737-100/-200: Pratt & Whitney JT8D      737 Classic (-300/-400/-500): CFM56-3
  737 NG (-600/-700/-800/-900): CFM56-7B   737 MAX: LEAP-1B
Kept only if the directive's own text names one of these engine families, so A320 (CFM56-5) directives drop out.
"""
import concurrent.futures as cf, json, re
from fetch import DOCS, ROOT, listing, one

FAMILIES = {"JT8D": r"\bJT8D", "CFM56-3": r"CFM56-3", "CFM56-7B": r"CFM56-7", "LEAP-1B": r"LEAP-1B"}
TERMS = ['"airworthiness directives" "CFM International"', '"airworthiness directives" CFM56', '"airworthiness directives" "LEAP-1B"',
         '"airworthiness directives" JT8D', '"airworthiness directives" "Pratt & Whitney" JT8D']

if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    airframe = {r["document_number"] for r in json.loads((ROOT / "data" / "index.json").read_text(encoding="utf8"))}
    rows = {}
    for term in TERMS:
        for r in listing(term):
            if "irworthiness" in r["title"] and r.get("raw_text_url") and r["document_number"] not in airframe:
                rows[r["document_number"]] = r
    with cf.ThreadPoolExecutor(4) as ex:
        sizes = dict(zip(rows, ex.map(one, rows.values())))
    keep = []
    for k, r in rows.items():
        if not sizes[k]:
            continue
        text = (DOCS / f"{k}.txt").read_text(encoding="utf8")
        fam = [f for f, rx in FAMILIES.items() if re.search(rx, text)]
        if fam and "engine" in (r["title"] + text[:3000]).lower():
            keep.append({**r, "engines": fam})
    keep.sort(key=lambda r: (r["publication_date"], r["document_number"]))
    (ROOT / "data" / "index_engines.json").write_text(json.dumps(keep, indent=1), encoding="utf8")
    print(len(rows), "found,", len(keep), "kept for 737 engines:",
          {f: sum(f in r["engines"] for r in keep) for f in FAMILIES}, "| about", sum(sizes[r["document_number"]] for r in keep) // 4, "tokens raw")
