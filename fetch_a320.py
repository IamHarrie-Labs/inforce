"""Download the FAA airworthiness directives for the Airbus A320 family (Federal Register, free, no key).

Airframe: A318, A319, A320, A321 (the A320 family, including the neo).
Engines:  CFM56-5 (A and B), IAE V2500, CFM LEAP-1A, Pratt & Whitney PW1100G.
Airframe directives are kept only if their title or summary names one of the four models; engine directives only if
their own text names one of the engine families and says it is about engines.
"""
import concurrent.futures as cf, json, re
from fetch import DOCS, ROOT, listing, one

AIRFRAME = ['"airworthiness directives" "Model A318"', '"airworthiness directives" "Model A319"',
            '"airworthiness directives" "Model A320"', '"airworthiness directives" "Model A321"',
            '"airworthiness directives" "Airbus SAS" A320', '"airworthiness directives" "Airbus SAS" A321',
            '"airworthiness directives" "Airbus SAS" A319', '"airworthiness directives" Airbus A320',
            '"airworthiness directives" Airbus A321', '"airworthiness directives" Airbus A319']      # since about 2011 the title says only "Airbus SAS Airplanes"
FAMILIES = {"CFM56-5": r"CFM56-5", "V2500": r"\bV2500|V2522|V2524|V2527|V2530|V2533", "LEAP-1A": r"LEAP-1A", "PW1100G": r"PW11\d\dG"}
ENGINE_TERMS = ['"airworthiness directives" "CFM56-5"', '"airworthiness directives" "CFM56-5B"', '"airworthiness directives" V2500',
                '"airworthiness directives" "International Aero Engines"', '"airworthiness directives" "LEAP-1A"',
                '"airworthiness directives" PW1100G', '"airworthiness directives" "PW1127G"']
MODEL = re.compile(r"\bA3(18|19|20|21)\b")

if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    air = {}
    for term in AIRFRAME:
        for r in listing(term):
            if "irworthiness" in r["title"] and "Airbus" in r["title"] and r.get("raw_text_url") and (
                    MODEL.search(r["title"]) or MODEL.search(r.get("abstract") or "")):
                air[r["document_number"]] = r
    eng = {}
    for term in ENGINE_TERMS:
        for r in listing(term):
            if "irworthiness" in r["title"] and r.get("raw_text_url") and r["document_number"] not in air:
                eng[r["document_number"]] = r
    with cf.ThreadPoolExecutor(2) as ex:
        sizes = dict(zip(list(air) + list(eng), ex.map(one, list(air.values()) + list(eng.values()))))
    a_keep = sorted((r for k, r in air.items() if sizes[k]), key=lambda r: (r["publication_date"], r["document_number"]))
    e_keep = []
    for k, r in eng.items():
        if not sizes[k]:
            continue
        text = (DOCS / f"{k}.txt").read_text(encoding="utf8")
        fam = [f for f, rx in FAMILIES.items() if re.search(rx, text)]
        if fam and "engine" in (r["title"] + text[:3000]).lower():
            e_keep.append({**r, "engines": fam})
    e_keep.sort(key=lambda r: (r["publication_date"], r["document_number"]))
    (ROOT / "data" / "index_a320.json").write_text(json.dumps(a_keep, indent=1), encoding="utf8")
    (ROOT / "data" / "index_a320_engines.json").write_text(json.dumps(e_keep, indent=1), encoding="utf8")
    print(len(a_keep), "airframe and", len(e_keep), "engine directives:", {f: sum(f in r["engines"] for r in e_keep) for f in FAMILIES},
          "| about", (sum(sizes[r["document_number"]] for r in a_keep) + sum(sizes[r["document_number"]] for r in e_keep)) // 4, "tokens raw")
