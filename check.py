"""Second pass for Savant: re-read the same (cached) orders, check the first answer, and quote evidence.

Code then checks every quote against the order's own text. A link whose quote is not found is flagged.
This is a method change made after the contest test, so it is reported separately from that test.

  python check.py --cases 1          one aircraft
  python check.py                    all five, in parallel
  python check.py --score            score what is saved
"""
import argparse, collections, concurrent.futures as cf, json, re, time
from pathlib import Path
from contest import ANSWER, Client, ask, tokens
from run import cost

DATA = Path(__file__).parent / "data"
OUT = DATA / "check_answers.jsonl"
CHECK = """Check your answer against the orders above, then return the complete corrected answer.
1. Go through the orders that cover this model from newest to oldest. For each, decide whether it replaces, ends or changes a duty in any earlier order shown: look for the same part or location, the same service bulletin family, earlier inspections it makes repetitive, adds to, or ends with a terminating action. Add the links you missed.
2. The newer order is always the one with the later date. Put it in "newer".
3. Drop any link you cannot support from the text.
4. Recheck in_force: every order covering this model and not replaced by a later order on or before the date.
For every link, put in "quote" an exact sentence fragment of 6 to 25 words, copied from the NEWER order, that shows the link."""
QLINK = {"type": "object", "additionalProperties": False, "required": ["newer", "older", "kind", "quote", "reason"],
         "properties": {"newer": {"type": "string"}, "older": {"type": "string"}, "kind": {"type": "string", "enum": ["replaced", "affected"]},
                        "quote": {"type": "string"}, "reason": {"type": "string"}}}
QANSWER = {"name": "checked_answer", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["in_force", "links"],
    "properties": {"in_force": {"type": "array", "items": {"type": "string"}}, "links": {"type": "array", "items": QLINK}}}}

norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def quote_ok(docs, link):
    q = norm(link["quote"])
    return len(q.split()) >= 4 and link["newer"] in docs and q in norm(docs[link["newer"]]["text"])


def load():
    return [json.loads(x) for x in OUT.read_text(encoding="utf8").splitlines()] if OUT.exists() else []


def score():
    docs = {d["id"]: d for d in json.loads((DATA / "corpus.json").read_text(encoding="utf8"))}
    cases = {c["case"]: c for c in json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))}
    first = {(r["case"], r["run"]): r for r in map(json.loads, (DATA / "aircraft_answers.jsonl").read_text(encoding="utf8").splitlines()) if r["arm"] == "savant"}
    fix = lambda a, b: (b, a) if a in docs and b in docs and docs[a]["date"] < docs[b]["date"] else (a, b)
    t = collections.Counter()
    for r in load():
        c = cases[r["case"]]; g = {tuple(x) for x in c["links"]}; gi = set(c["in_force"])
        variants = {"first pass": {fix(l["newer"], l["older"]) for l in first[r["case"], r["run"]]["links"]},
                    "checked": {fix(l["newer"], l["older"]) for l in r["links"]},
                    "checked, quote verified": {fix(l["newer"], l["older"]) for l in r["links"] if quote_ok(docs, l)}}
        for k, s in variants.items():
            t[k, "tp"] += len(s & g); t[k, "fp"] += len(s - g); t[k, "fn"] += len(g - s)
        for k, s in (("first pass", set(first[r["case"], r["run"]]["in_force"])), ("checked", set(r["in_force"]))):
            t[k, "imiss"] += len(gi - s); t[k, "iextra"] += len(s - gi)
        t["usd"] += r["usd"]; t["n"] += 1; t["q"] += sum(quote_ok(docs, l) for l in r["links"]); t["ql"] += len(r["links"])
    print(f"{t['n']} aircraft checked, ${t['usd']:.2f}; quotes found in the text: {t['q']} of {t['ql']}")
    for k in ("first pass", "checked", "checked, quote verified"):
        tp, fp, fn = t[k, "tp"], t[k, "fp"], t[k, "fn"]
        extra = f" | in force: missed {t[k, 'imiss']}, extra {t[k, 'iextra']}" if (k, "imiss") in t else ""
        print(f"{k:24} links {tp}/{tp + fn} found, precision {tp / max(1, tp + fp):.0%}, F1 {2 * tp / max(1, 2 * tp + fp + fn):.0%}{extra}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=int)
    p.add_argument("--run", type=int, default=1, help="which first-pass Savant answer to check")
    p.add_argument("--score", action="store_true")
    a = p.parse_args()
    if a.score:
        return score()
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    cases = json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))[:a.cases]
    first = {(r["case"], r["run"]): r for r in map(json.loads, (DATA / "aircraft_answers.jsonl").read_text(encoding="utf8").splitlines()) if r["arm"] == "savant"}
    done = {(r["case"], r["run"]) for r in load()}
    client = Client("high")

    def one(c):
        if (c["case"], a.run) in done:
            return
        f = first[c["case"], a.run]
        msgs = ask(c, [d for d in docs if d["date"] <= c["date"]])
        msgs += [{"role": "assistant", "content": json.dumps({"in_force": f["in_force"], "links": f["links"]})},
                 {"role": "user", "content": CHECK}]
        t0 = time.time()
        ans, usage = client(msgs, QANSWER, "in-force-aircraft-savant", 64000)   # same cache key as the first pass
        if ans is None:
            print(f"FAILED {c['case']}, rerun to retry", flush=True)
            return
        rec = {"case": c["case"], "run": a.run, **ans, "usage": usage, "seconds": round(time.time() - t0, 1), "usd": round(cost(usage), 4)}
        with OUT.open("a", encoding="utf8") as fh:
            fh.write(json.dumps(rec) + "\n")
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        print(f"{c['case']}: {len(ans['links'])} links, {usage.get('prompt_tokens', 0):,} in ({cached:,} cached), {rec['seconds']}s, ${rec['usd']}", flush=True)

    with cf.ThreadPoolExecutor(5) as ex:
        list(ex.map(one, cases))
    score()


if __name__ == "__main__":
    main()
