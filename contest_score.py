"""Score the aircraft test and apply the rule fixed before any model call."""
import collections, csv, json, random, sys
from pathlib import Path

DATA = Path(__file__).parent / "data"
LINK_LEAD = 0.10      # Savant's link F1 must beat the best rival by 10 points
FORCE_SLACK = 0.05    # and it may not miss over 5 points more applicable orders than that best rival


def f1(tp, said, gold):
    p, r = tp / said if said else 0, tp / gold if gold else 0
    return p, r, 2 * p * r / (p + r) if p + r else 0


def main(*paths, by_date=False):
    paths = [Path(p) for p in paths] or [DATA / "aircraft_answers.jsonl"]
    path = paths[-1]
    docs = {d["id"]: d for d in json.loads((DATA / "corpus.json").read_text(encoding="utf8"))}
    cases = {c["case"]: c for c in json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))}
    rows = [json.loads(x) for p in paths for x in p.read_text(encoding="utf8").splitlines()]
    runs = collections.Counter((r["arm"], r["case"]) for r in rows)
    vf, vl, rejected, swapped, why = *(collections.Counter() for _ in range(4)), {}
    for r in rows:
        day = cases[r["case"]]["date"]
        for x in set(r["in_force"]):
            if x in docs and docs[x]["date"] <= day:
                vf[r["arm"], r["case"], x] += 1
            else:
                rejected[r["arm"]] += 1
        pairs = {(l["newer"], l["older"]): l["reason"] for l in r["links"]}
        if by_date:   # the dates are known, so code can tell which order is newer; a swapped pair is turned round
            turn = lambda n, o: n in docs and o in docs and docs[n]["date"] < docs[o]["date"]
            swapped[r["arm"]] += sum(turn(n, o) for n, o in pairs)
            pairs = {((o, n) if turn(n, o) else (n, o)): w for (n, o), w in pairs.items()}
        for (n, o), reason in pairs.items():
            if n in docs and o in docs and docs[n]["date"] <= day and docs[o]["date"] < docs[n]["date"]:
                vl[r["arm"], r["case"], n, o] += 1
                why[r["arm"], n, o] = reason
            else:
                rejected[r["arm"]] += 1
    arms = [a for a in ("savant", "search", "loop", "longcards", "pairs") if any(r["arm"] == a for r in rows)]
    common = [c for c in cases if all(runs[a, c] for a in arms)]
    print(f"{len(common)} of {len(cases)} aircraft answered by every method; runs per answer: {min(runs.values())} to {max(runs.values())}\n")
    print(f"{'':10}{'--- links between orders ---':>34}{'--- orders that apply ---':>34}")
    print(f"{'method':10}{'found':>10}{'precision':>11}{'F1':>7}{'missed':>14}{'precision':>11}{'F1':>7}{'rejected':>10}{'USD':>8}{'seconds':>9}")
    res, hits, said_links = {}, {}, {}
    for a in arms:
        need = lambda c: runs[a, c] / 2
        tp = said = gold = ftp = fsaid = fgold = 0
        hits[a], said_links[a] = set(), set()
        for c in common:
            case = cases[c]
            skip = set(case["unknown"])
            g = {tuple(x) for x in case["links"]}
            s = {(n, o) for (aa, cc, n, o), k in vl.items() if aa == a and cc == c and k > need(c)}
            s = {x for x in s if not skip & set(x)}
            tp, said, gold = tp + len(g & s), said + len(s), gold + len(g)
            hits[a] |= {(c, *x) for x in g & s}
            said_links[a] |= {(c, *x) for x in s}
            gf, sf = set(case["in_force"]), {x for (aa, cc, x), k in vf.items() if aa == a and cc == c and k > need(c)} - skip
            ftp, fsaid, fgold = ftp + len(gf & sf), fsaid + len(sf), fgold + len(gf)
        lp, lr, lf = f1(tp, said, gold)
        fp, fr, ff = f1(ftp, fsaid, fgold)
        res[a] = {"link": lf, "recall": fr}
        mine = [r for r in rows if r["arm"] == a and r["case"] in common]
        usd, sec = sum(r["usd"] for r in mine) / len(mine), sum(r["seconds"] for r in mine) / len(mine)
        print(f"{a:10}{tp:>6}/{gold:<3}{lp:>11.0%}{lf:>7.0%}{fgold - ftp:>8}/{fgold:<5}{fp:>11.0%}{ff:>7.0%}{rejected[a]:>10}{usd:>8.2f}{sec:>9.0f}")
    if by_date:
        print("pairs turned round:", ", ".join(f"{a} {swapped[a]}" for a in arms))
    if "savant" not in arms or len(arms) < 2:
        return
    best = max((a for a in arms if a != "savant"), key=lambda a: res[a]["link"])
    lead = res["savant"]["link"] - res[best]["link"]
    print(f"\nStrongest rival on links: {best}. Savant's lead in F1: {lead:+.0%}")
    uniq = {(n, o) for c in common for n, o in map(tuple, cases[c]["links"])}
    won = {a: {(n, o) for _, n, o in hits[a]} for a in ("savant", best)}
    only_s, only_b = len(won["savant"] - won[best]), len(won[best] - won["savant"])
    print(f"Of {len(uniq)} different true links: {only_s} found only by Savant, {only_b} found only by {best}")
    u, rnd = sorted(uniq), random.Random(0)
    diff = sorted(sum((x in won["savant"]) - (x in won[best]) for x in (rnd.choice(u) for _ in u)) / len(u) for _ in range(2000))
    print(f"Lead in links found: 95% range {diff[50]:+.0%} to {diff[1949]:+.0%}")
    ok1 = lead >= LINK_LEAD and diff[50] > 0
    ok2 = res["savant"]["recall"] >= res[best]["recall"] - FORCE_SLACK
    print(f"\nRule 1, clear lead on links ({LINK_LEAD:.0%} or more, range above zero): {'PASS' if ok1 else 'FAIL'}")
    print(f"Rule 2, does not miss more applicable orders (within {FORCE_SLACK:.0%}): {'PASS' if ok2 else 'FAIL'}")
    # the three original methods need three runs; the two tougher ones (tough.py) are run once
    full = len(common) == len(cases) and all(k >= (1 if a in ("longcards", "pairs") else 3) for (a, _), k in runs.items())
    print("VERDICT:", ("keep In Force" if ok1 and ok2 else "drop In Force for the contest") if full
          else "none yet. This is a partial run; the verdict needs all five aircraft and three runs of each original method.")
    extra = path.parent / (path.stem + "_unstated_links.csv")
    seen, out = set(), []
    for c, n, o in sorted(said_links["savant"]):
        if (n, o) not in {tuple(x) for x in cases[c]["links"]} and (n, o) not in seen:
            seen.add((n, o))
            out.append(["", docs[n]["ad"], docs[o]["ad"], why.get(("savant", n, o), ""), docs[n]["url"], docs[o]["url"]])
    with extra.open("w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([["real (y/n)", "newer AD", "older AD", "Savant's reason", "newer link", "older link"]] + out)
    print(f"{len(out)} links Savant claims that the FAA text does not state: see {extra.name}")


if __name__ == "__main__":
    print("##### STRICT: as answered (the rule as first written)\n")
    main(*sys.argv[1:])
    # Added 15 December, after Savant was seen swapping the newer/older boxes on one aircraft. Applied to every method.
    print("\n\n##### DIRECTION SET BY DATE\n")
    main(*sys.argv[1:], by_date=True)
