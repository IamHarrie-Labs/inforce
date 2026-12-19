"""Score the answers and apply the kill rule that was fixed before any model call."""
import collections, csv, json, random, sys
from pathlib import Path

DATA = Path(__file__).parent / "data"
LEAD_NEEDED = 0.25   # Savant must beat search by 25 points on recall
REAL_NEEDED = 0.50   # at least half of the hand-checked extra links must be real


def main(path=DATA / "answers.jsonl"):
    docs = {d["id"]: d for d in json.loads((DATA / "corpus.json").read_text(encoding="utf8"))}
    targets = {t["id"]: t for t in json.loads((DATA / "targets.json").read_text(encoding="utf8"))}
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf8").splitlines()]
    votes, runs = collections.defaultdict(collections.Counter), collections.Counter()
    bad_ids = collections.Counter()
    for r in rows:
        runs[r["arm"], r["id"]] += 1
        for x in {x["id"] for x in r["links"]}:
            if x not in docs or docs[x]["date"] >= docs[r["id"]]["date"]:
                bad_ids[r["arm"]] += 1   # invented, or not earlier than the target: rejected by code
            else:
                votes[r["arm"], r["id"]][x] += 1
    arms = sorted({r["arm"] for r in rows})
    common = [t for t in targets if all(runs[a, t] for a in arms)]   # only compare targets every arm answered
    picked = {(a, t): {x for x, n in votes[a, t].items() if n * 2 > runs[a, t]} for a in arms for t in common}
    print(f"{len(common)} of {len(targets)} targets answered by every arm\n")
    print(f"{'arm':8}{'replaced':>12}{'affected':>12}{'all links':>12}{'precision':>11}{'false alarms':>14}{'rejected':>10}")
    rec = {}
    for a in arms:
        hit, n = collections.Counter(), collections.Counter()
        for t in common:
            for k in ("replaced", "affected"):
                hit[k] += len(picked[a, t] & set(targets[t][k]))
                n[k] += len(targets[t][k])
        said = sum(len(picked[a, t]) for t in common)
        ctl = [t for t in common if targets[t]["kind"] == "control"]
        fa = sum(bool(picked[a, t]) for t in ctl)
        h, m = sum(hit.values()), sum(n.values())
        rec[a] = h / m if m else 0
        print(f"{a:8}{hit['replaced']:>8}/{n['replaced']:<3}{hit['affected']:>8}/{n['affected']:<3}{h:>8}/{m:<3}"
              f"{h / said if said else 0:>10.0%}{fa:>10}/{len(ctl):<3}{bad_ids[a]:>10}")
    if not {"savant", "search"} <= set(arms):
        return
    lead = rec["savant"] - rec["search"]
    rnd, boots = random.Random(0), []
    for _ in range(2000):
        s = [rnd.choice(common) for _ in common]
        m = sum(len(targets[t]["gold"]) for t in s)
        if m:
            boots.append(sum(len(picked["savant", t] & set(targets[t]["gold"])) - len(picked["search", t] & set(targets[t]["gold"])) for t in s) / m)
    boots.sort()
    print(f"\nSavant lead: {lead:+.0%} (95% range {boots[int(.025 * len(boots))]:+.0%} to {boots[int(.975 * len(boots))]:+.0%})")
    extras = Path(path).parent / "extras_to_check.csv"
    if not extras.exists():
        ex = [(t, x) for t in common for x in picked["savant", t] - set(targets[t]["gold"])]
        rnd.shuffle(ex)
        why = {(r["id"], x["id"]): x["reason"] for r in rows if r["arm"] == "savant" for x in r["links"]}
        with extras.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["real (y/n)", "newer AD", "older AD", "Savant's reason", "newer link", "older link"])
            for t, x in ex[:20]:
                w.writerow(["", docs[t]["ad"], docs[x]["ad"], why.get((t, x), ""), docs[t]["url"], docs[x]["url"]])
        print(f"{min(len(ex), 20)} extra links written to {extras.name} for you to check by hand")
    marks = [r["real (y/n)"].strip().lower() for r in csv.DictReader(extras.open(encoding="utf-8-sig"))]
    marks = [m for m in marks if m in ("y", "n")]
    print(f"\nRule 1, lead of at least {LEAD_NEEDED:.0%}: {'PASS' if lead >= LEAD_NEEDED else 'FAIL'}")
    if marks:
        real = marks.count("y") / len(marks)
        print(f"Rule 2, at least {REAL_NEEDED:.0%} of extra links real: {'PASS' if real >= REAL_NEEDED else 'FAIL'} ({real:.0%} of {len(marks)} checked)")
    else:
        print("Rule 2, extra links real: NOT CHECKED YET (fill in the first column of the CSV, then rerun)")
    if len(common) < len(targets):
        print("Partial run: treat this as a smoke test, not a verdict.")


if __name__ == "__main__":
    main(*sys.argv[1:])
