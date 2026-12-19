"""Facts behind "what breaks when the history is split", from saved test answers (no model calls).

A  agreement across 3 runs predicts correctness (after-the-fact analysis)
B  where Savant and the pipeline disagree, who is right (after-the-fact analysis)
C  how often 128K search shows both directives of a true link (no model)
D  how far apart linked directives sit in the one-request prompt
E  records-audit test, if audit_answers.jsonl is complete

  python proof.py        writes data/proof.json
"""
import collections, json, statistics, subprocess, sys
from pathlib import Path
from search import BM25, pack

DATA = Path(__file__).parent / "data"


def main():
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    D = {d["id"]: d for d in docs}
    cases = json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))
    fix = lambda a, b: (b, a) if D[a]["date"] < D[b]["date"] else (a, b)
    R = collections.defaultdict(list)
    for line in (DATA / "aircraft_answers.jsonl").read_text(encoding="utf8").splitlines():
        r = json.loads(line)
        R[r["arm"], r["case"]].append(r)
    links = lambda r: {fix(l["newer"], l["older"]) for l in r["links"] if l["newer"] in D and l["older"] in D}

    tiers = collections.Counter()
    for c in cases:
        g, gi = {tuple(x) for x in c["links"]}, set(c["in_force"])
        for p, k in collections.Counter(p for r in R["savant", c["case"]] for p in links(r)).items():
            tiers["links", k, "n"] += 1; tiers["links", k, "ok"] += p in g
        for x, k in collections.Counter(x for r in R["savant", c["case"]] for x in set(r["in_force"])).items():
            tiers["force", k, "n"] += 1; tiers["force", k, "ok"] += x in gi
    A = [{"runs": k, "links_ok": tiers["links", k, "ok"], "links_n": tiers["links", k, "n"],
          "force_ok": tiers["force", k, "ok"], "force_n": tiers["force", k, "n"]} for k in (3, 2, 1)]

    B = collections.Counter()
    for c in cases:
        g = {tuple(x) for x in c["links"]}
        maj = lambda arm: {p for p, k in collections.Counter(p for r in R[arm, c["case"]] for p in links(r)).items() if k >= 2}
        s, lp = maj("savant"), maj("loop")
        for name, S in (("both", s & lp), ("savant_only", s - lp), ("loop_only", lp - s)):
            B[name + "_n"] += len(S); B[name + "_ok"] += len(S & g)

    bm, C = BM25(docs), {"both_seen": 0, "links": 0}
    for c in cases:
        q = f"This AD applies to The Boeing Company Model {c['model']} series airplanes, certificated in any category"
        seen = {d["id"] for d in pack(bm, {"text": q, "date": c["date"] + "~"})}
        g = {tuple(x) for x in c["links"]}
        C["links"] += len(g); C["both_seen"] += sum(a in seen and o in seen for a, o in g)

    pos, acc = {}, 0
    for d in docs:
        pos[d["id"]] = acc; acc += len(d["text"]) // 4 + 12
    gaps = sorted(abs(pos[a] - pos[b]) for a, b in {tuple(x) for c in cases for x in c["links"]})
    Dd = {"links": len(gaps), "median": int(statistics.median(gaps)), "over_128k": sum(x > 128_000 for x in gaps),
          "over_500k": sum(x > 500_000 for x in gaps), "max": max(gaps)}

    E = None
    if (DATA / "audit_answers.jsonl").exists():
        out = subprocess.run([sys.executable, "audit.py", "--score"], capture_output=True, text=True, encoding="utf8").stdout
        if "VERDICT" in out:
            E = out
    proof = {"A_agreement": A, "B_disagreement": dict(B), "C_search_sees_both": C, "D_distance_tokens": Dd, "E_audit": E,
             "note": "A and B were analysed after the pre-registered test; C and D need no model; E has its rule fixed before any run."}
    (DATA / "proof.json").write_text(json.dumps(proof, indent=1), encoding="utf8")
    print(json.dumps(proof, indent=1))


if __name__ == "__main__":
    main()
