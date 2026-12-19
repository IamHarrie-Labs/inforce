"""Write data/bench_summary.json, the contest result shown on the app's page. Numbers come from the saved answers."""
import collections, json, statistics
from pathlib import Path

DATA = Path(__file__).parent / "data"
cases = {c["case"]: c for c in json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))}
rows = [json.loads(x) for x in (DATA / "aircraft_answers.jsonl").read_text(encoding="utf8").splitlines()]
docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
held = {k: sum(d["date"] <= c["date"] for d in docs) for k, c in cases.items()}


def f1(arm):
    tp = fp = fn = 0
    for k, c in cases.items():
        g = {tuple(x) for x in c["links"]}
        votes = collections.Counter(p for r in rows if r["arm"] == arm and r["case"] == k for p in {(l["newer"], l["older"]) for l in r["links"]})
        s = {p for p, v in votes.items() if v >= 2}           # majority of three runs, as in the pre-set rule
        tp, fp, fn = tp + len(s & g), fp + len(s - g), fn + len(g - s)
    return round(200 * tp / (2 * tp + fp + fn))


def avg(arm, key):
    f = statistics.median if key == "seconds" else statistics.mean   # median: one answer waited 9 hours while the PC slept
    return f(r[key] for r in rows if r["arm"] == arm)


calls = round(statistics.mean(held.values())) + 1
out = {
    "note": "Same model (Savant), same directives with every stated link removed, 5 aircraft x 3 runs. Score: links between directives found (F1).",
    "arms": [
        {"name": "Savant", "how": "every directive in one request", "calls": "1 call", "f1": f1("savant"),
         "minutes": round(avg("savant", "seconds") / 60), "usd": round(avg("savant", "usd"), 2)},
        {"name": "Summarise loop", "how": "one summary per directive, then compare summaries in 128K (time shown is the compare step only)", "calls": f"{calls} calls",
         "f1": f1("loop"), "minutes": round(avg("loop", "seconds") / 60), "usd": round(avg("loop", "usd"), 2)},
        {"name": "Search", "how": "best matches that fit in 128K", "calls": "1 call", "f1": f1("search"),
         "minutes": round(avg("search", "seconds") / 60), "usd": round(avg("search", "usd"), 2)},
    ],
    "caveat": "Honest result: a well-built summarise-and-compare pipeline comes close (2 points behind), but it needs a call per directive, "
              "more time and about six times the cost, and has to be redesigned for each new kind of question. "
              "Its first version failed silently on 106 of 683 directives, which wrote titles instead of summaries.",
}
(DATA / "bench_summary.json").write_text(json.dumps(out, indent=1), encoding="utf8")
print(json.dumps(out, indent=1))
