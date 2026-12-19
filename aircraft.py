"""Build five whole-aircraft cases and their answer key from data/corpus.json.

For a model and a date the key holds:
  in_force : orders whose applicability paragraph names the model and that no held order had replaced by that date
  links    : (newer, older) pairs where both name the model and the FAA says the newer replaces or affects the older
Orders limited to serial or line numbers count as "may apply", because the case gives no serial number.
"""
import json, re
from pathlib import Path
import build

DATA = Path(__file__).parent / "data"
CASES = [("737-200", "2004-12-31"), ("737-500", "2010-12-31"), ("737-300", "2014-12-31"),
         ("737-700", "2018-12-31"), ("737-800", "2026-12-01")]
OLD, NG = ["100", "200", "300", "400", "500"], ["600", "700", "800", "900"]


def applicability(rule):
    """The paragraph that says which aircraft are covered."""
    m = re.search(r"Applicability:? (.*?)(?:\(d\) [A-Z]|Compliance: |Note 1: |\(d\) Subject|Unsafe Condition|$)", rule)
    if m and "737" in m.group(1):
        return m.group(1)
    m = re.search(r"(?:This AD applies to|applies to) (.*?)(?:Unsafe Condition|Compliance|Subject|$)", rule)
    return m.group(1) if m else None


def models(text):
    """Series numbers named for the 737, e.g. 'Model 737-600, -700, -700C, -800' -> {600, 700, 800}; 'ALL' if none given."""
    out = set()
    text = re.sub(r"\b(?:excluding|except(?: for)?|other than)\b[^.;]*", " ", text)
    for m in re.finditer(r"737(?!-?\d{2}[A-Z])((?:-\d{3,4}[A-Z]{0,2}|-[89]\b|-10\b)?(?:(?:,| and| or|, and|, or|/)?\s*(?:Model )?(?:737)?-(?:\d{3,4}[A-Z]{0,2}|[89]\b|10\b))*)", text):
        s = re.findall(r"-(\d{3,4}|[89]\b|10\b)", m.group(1))
        if s:
            out |= set(s)
        elif re.match(r"737(?: series| airplanes|(?:, (?:and )?7\d7)+)", text[m.start():]):
            out.add("ALL")
    return out


def covers(named, series):
    return series in named or "ALL" in named


def main():
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    by, unknown = {d["id"]: d for d in docs}, []
    for d in docs:
        raw = build.clean((DATA / "docs" / (d["fr"] + ".txt")).read_text(encoding="utf8"))
        rule = build.split_doc(raw)[2]
        a = applicability(rule)
        d["models"] = sorted(models(a)) if a else []
        if a is None or "preceding applicability" in a or ("737" in a and not d["models"]):
            unknown.append(d["id"])
    cases = []
    for model, date in CASES:
        series = model.split("-")[1]
        held = [d for d in docs if d["date"] <= date]
        mine = {d["id"] for d in held if covers(d["models"], series)}
        dead = {x for d in held for x in d["replaced_in"]}
        links = sorted([d["id"], x] for d in held if d["id"] in mine for x in d["replaced_in"] + d["affected_in"] if x in mine)
        cases.append({"case": f"{model} on {date}", "model": model, "date": date, "in_force": sorted(mine - dead),
                      "dead": sorted(mine & dead), "links": links, "unknown": [u for u in unknown if by[u]["date"] <= date]})
        size = sum(len(d["text"]) for d in held) // 4
        print(f"{cases[-1]['case']}: {len(held)} orders held (~{size:,} tokens), {len(mine - dead)} in force, "
              f"{len(mine & dead)} replaced, {len(links)} links")
    (DATA / "aircraft.json").write_text(json.dumps(cases, indent=1), encoding="utf8")
    print("unique links:", len({tuple(l) for c in cases for l in c["links"]}), "| orders with no readable 737 applicability:", len(unknown))
    return docs, cases, unknown


if __name__ == "__main__":
    main()
