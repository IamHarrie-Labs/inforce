"""Records audit test: check an aircraft's AD status sheet against the whole directive history.

Each sheet starts as the true list of orders in force (from the FAA's own statements), then has known gaps planted:
  missing         an order that applies and is in force was left off the sheet
  superseded      an order a later order replaced is still on the sheet
  not_applicable  an order that never covered this model is on the sheet
Orders whose coverage the key could not settle ("unknown") are never planted and never scored.

Same three methods and the same hidden-link text as contest.py:
  savant  every order up to the date plus the sheet, one request
  search  the best 128K of orders for this model plus the sheet, one request
  loop    the checked summary of every order (made once, reused) plus the sheet, one 128K request

RULE, FIXED ON 17 DECEMBER BEFORE ANY MODEL SAW A SHEET (majority of 3 runs, all 5 aircraft):
  1. Savant's F1 on findings beats the best rival by at least 10 points, and the 95% range of its lead
     in findings caught stays above zero.
  2. Savant flags correct sheet rows no more than 5 points more often than that rival.
  Otherwise we report it as no clear advantage.

  python audit.py --dry-run
  python audit.py --runs 3            finished calls are skipped if you rerun
  python audit.py --score
"""
import argparse, collections, concurrent.futures as cf, json, random, threading, time
from pathlib import Path
from contest import Client, tokens
from run import cost, render
from search import BM25, pack

DATA = Path(__file__).parent / "data"
OUT = DATA / "audit_answers.jsonl"
SHEETS = DATA / "audit_sheets.json"
SEED, N_MISSING, N_SUPERSEDED, N_NA = 737, 10, 8, 8
TASK = """You are given FAA airworthiness orders, oldest first, each with a neutral ID and date. Every statement that one order replaces or changes another was removed, so you must work that out from the content.
After the orders comes an operator's status sheet: the orders they track as applicable to one aircraft. Audit the sheet against the orders and report every problem:
- missing: an order that may apply to this model, is in force on the date, and is not on the sheet. Include orders limited to certain serial or line numbers or installed parts, because those are not given.
- superseded: an order on the sheet that a later order, issued on or before the date, replaced.
- not_applicable: an order on the sheet that does not cover this model at all.
Report only problems. Missing an applicable order is the worst mistake."""
FINDING = {"type": "object", "additionalProperties": False, "required": ["id", "issue", "reason"],
           "properties": {"id": {"type": "string"}, "issue": {"type": "string", "enum": ["missing", "superseded", "not_applicable"]},
                          "reason": {"type": "string"}}}
AUDIT = {"name": "audit", "strict": True, "schema": {"type": "object", "additionalProperties": False, "required": ["findings"],
         "properties": {"findings": {"type": "array", "items": FINDING}}}}
ISSUES = ("missing", "superseded", "not_applicable")


def make_sheets(docs, cases):
    """Planted gaps, from a fixed seed, so every method audits the same sheets."""
    rnd, out = random.Random(SEED), []
    for c in cases:
        held = [d["id"] for d in docs if d["date"] <= c["date"]]
        mine = set(c["in_force"]) | set(c["dead"])
        pool_na = sorted(set(held) - mine - set(c["unknown"]))
        missing = sorted(rnd.sample(c["in_force"], N_MISSING))
        superseded = sorted(rnd.sample(c["dead"], min(N_SUPERSEDED, len(c["dead"]))))
        na = sorted(rnd.sample(pool_na, N_NA))
        rows = sorted(set(c["in_force"]) - set(missing) | set(superseded) | set(na))
        out.append({"case": c["case"], "rows": rows, "correct": sorted(set(rows) - set(superseded) - set(na)),
                    "truth": [{"id": i, "issue": k} for k, ids in (("missing", missing), ("superseded", superseded), ("not_applicable", na)) for i in ids]})
    return out


def sheet_text(sheet, case):
    lines = [f"{i} | tracked as applicable" for i in sheet["rows"]]
    return f"STATUS SHEET\nAircraft: Boeing {case['model']} series. Date: {case['date']}. {len(lines)} orders tracked.\n" + "\n".join(lines)


def messages(case, sheet, ctx, note=""):
    return [{"role": "system", "content": TASK},
            {"role": "user", "content": f"ORDERS{note}\n\n{render(ctx)}\n\nEND OF ORDERS\n\n{sheet_text(sheet, case)}\n\nAudit this sheet."}]


def load(path=OUT):
    return [json.loads(x) for x in path.read_text(encoding="utf8").splitlines()] if path.exists() else []


def setup():
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    cases = json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))
    if not SHEETS.exists():
        SHEETS.write_text(json.dumps(make_sheets(docs, cases), indent=1), encoding="utf8")
    sheets = {s["case"]: s for s in json.loads(SHEETS.read_text(encoding="utf8"))}
    cards = {r["id"]: r for r in load(DATA / "aircraft_answers_cards.jsonl")}
    bm = BM25(docs)

    def context(arm, c):
        held = [d for d in docs if d["date"] <= c["date"]]
        if arm == "savant":
            return held, "", 0.0
        if arm == "search":
            q = f"This AD applies to The Boeing Company Model {c['model']} series airplanes, certificated in any category"
            return sorted(pack(bm, {"text": q, "date": c["date"] + "~"}, 440_000), key=lambda d: d["id"]), "", 0.0
        return [{**d, "text": cards[d["id"]]["card"]} for d in held], " (summaries)", sum(cost(cards[d["id"]]["usage"]) for d in held)
    return docs, cases, sheets, cards, context


def check_inputs(docs, cases, sheets, cards, context):
    """Every method's input is checked before anything is scored."""
    ids = {d["id"] for d in docs}
    for c in cases:
        s = sheets[c["case"]]
        assert set(s["rows"]) <= ids and len(s["truth"]) == N_MISSING + min(N_SUPERSEDED, len(c["dead"])) + N_NA, c["case"]
        assert not set(x["id"] for x in s["truth"] if x["issue"] == "missing") & set(s["rows"])
        held = [d for d in docs if d["date"] <= c["date"]]
        short = [d["id"] for d in held if len(cards[d["id"]]["card"].split()) < 40]
        assert not short, f"loop has {len(short)} title-only summaries"
        for arm in ("savant", "search", "loop"):
            ctx, note, _ = context(arm, c)
            n = tokens(messages(c, s, ctx, note))
            assert arm == "savant" or n <= 132_000, (arm, c["case"], n)
            print(f"  {c['case']:22} {arm:7} {len(ctx):4} orders shown, about {n:>9,} tokens")
        print(f"  {'':22} sheet: {len(s['rows'])} rows, planted: " + ", ".join(f"{k} {sum(x['issue'] == k for x in s['truth'])}" for k in ISSUES))


def score():
    cases = {c["case"]: c for c in json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))}
    sheets = {s["case"]: s for s in json.loads(SHEETS.read_text(encoding="utf8"))}
    rows = load()
    by = collections.defaultdict(list)
    for r in rows:
        by[r["arm"], r["case"]].append(r)
    arms = [a for a in ("savant", "search", "loop") if all(by[a, k] for k in cases)]
    runs = {a: min(len(by[a, k]) for k in cases) for a in arms}
    print(f"{len(rows)} answers; runs per method: {runs}\n")
    pred, truth = {}, {}
    for a in arms:
        for k in cases:
            votes = collections.Counter(f for r in by[a, k] for f in {(x["id"], x["issue"]) for x in r["findings"]})
            need = (len(by[a, k]) + 1) // 2 + (len(by[a, k]) % 2 == 0)
            pred[a, k] = {f for f, v in votes.items() if v >= max(1, need if len(by[a, k]) > 1 else 1)}
            truth[k] = {(x["id"], x["issue"]) for x in sheets[k]["truth"]}
    print(f"{'method':8} {'caught':>9} {'precision':>9} {'F1':>5} | " + " | ".join(f"{i:>14}" for i in ISSUES) + " | correct rows flagged | USD/answer")
    res = {}
    for a in arms:
        tp = sum(len(pred[a, k] & truth[k]) for k in cases); fp = sum(len(pred[a, k] - truth[k]) for k in cases)
        n = sum(len(truth[k]) for k in cases)
        per = [f"{sum(len({f for f in pred[a, k] & truth[k] if f[1] == i}) for k in cases):>3}/{sum(len({f for f in truth[k] if f[1] == i}) for k in cases):<3}" for i in ISSUES]
        flagged = sum(len({f[0] for f in pred[a, k]} & set(sheets[k]["correct"])) for k in cases)
        correct = sum(len(sheets[k]["correct"]) for k in cases)
        usd = sum(r["usd"] for k in cases for r in by[a, k]) / sum(len(by[a, k]) for k in cases)
        res[a] = {"f1": 200 * tp / (2 * tp + fp + (n - tp)), "flag": 100 * flagged / correct}
        print(f"{a:8} {tp:>4}/{n:<4} {tp / max(1, tp + fp):>9.0%} {res[a]['f1']:>4.0f}% | " + " | ".join(f"{p:>14}" for p in per) +
              f" | {flagged:>4} of {correct} ({res[a]['flag']:.1f}%) | ${usd:.3f}")
    if "savant" not in res or len(res) < 2:
        return
    best = max((a for a in res if a != "savant"), key=lambda a: res[a]["f1"])
    items = sorted((k, f) for k in cases for f in truth[k])
    rnd, diffs = random.Random(1), []
    for _ in range(2000):
        smp = [items[rnd.randrange(len(items))] for _ in items]
        diffs.append(sum((f in pred["savant", k]) - (f in pred[best, k]) for k, f in smp) / len(smp) * 100)
    diffs.sort()
    lo, hi = diffs[50], diffs[1949]
    lead = res["savant"]["f1"] - res[best]["f1"]
    r1 = lead >= 10 and lo > 0
    r2 = res["savant"]["flag"] <= res[best]["flag"] + 5
    full = all(v >= 3 for v in runs.values())
    print(f"\nStrongest rival: {best}. Savant's F1 lead: {lead:+.0f} points. Lead in findings caught, 95% range: {lo:+.0f} to {hi:+.0f} points")
    print(f"Rule 1 (lead of 10+ points, range above zero): {'PASS' if r1 else 'FAIL'}")
    print(f"Rule 2 (flags correct rows no more than 5 points more often): {'PASS' if r2 else 'FAIL'}")
    print("VERDICT: " + ("none yet, partial run" if not full else "clear advantage for one request" if r1 and r2 else "no clear advantage"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--arms", default="savant,search,loop")
    p.add_argument("--cases", type=int)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--score", action="store_true")
    a = p.parse_args()
    if a.score:
        return score()
    docs, cases, sheets, cards, context = setup()
    cases = cases[:a.cases]
    check_inputs(docs, cases, sheets, cards, context)
    if a.dry_run:
        return
    client, lock = Client("high"), threading.Lock()
    done = {(r["arm"], r["run"], r["case"]) for r in load()}
    jobs = [(arm, run, c) for run in range(1, a.runs + 1) for arm in a.arms.split(",") for c in cases if (arm, run, c["case"]) not in done]

    def one(job):
        arm, run, c = job
        ctx, note, extra = context(arm, c)
        t0 = time.time()
        ans, usage = client(messages(c, sheets[c["case"]], ctx, note), AUDIT, f"in-force-audit-{arm}-{c['date']}", 64000)
        if ans is None:
            print(f"FAILED {arm} run {run} {c['case']}, rerun to retry", flush=True)
            return
        rec = {"arm": arm, "run": run, "case": c["case"], **ans, "usage": usage, "seconds": round(time.time() - t0, 1),
               "usd": round(cost(usage) + extra, 4)}
        with lock, OUT.open("a", encoding="utf8") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{arm:7} run {run} {c['case']}: {len(ans['findings'])} findings, {usage.get('prompt_tokens', 0):,} tokens, {rec['seconds']}s", flush=True)

    with cf.ThreadPoolExecutor(5) as ex:
        list(ex.map(one, jobs))
    score()


if __name__ == "__main__":
    main()
