"""Build the featured A320 check from its saved answers, and print its numbers.

The check was asked in two goes. The first had one question for every airframe directive from 2017 to 2026, and its three
runs listed 22, 44 and 16: too short. split_a320.py asked that period again in five smaller ranges, over the same whole
history. This keeps the first go's other questions, uses the five ranges for 2017 on, and counts the cost of everything."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402

ID, SHORT = "demo-a320-2026-12-18", "airframe 2017 to 2026"
src = max((f for f in server.RUNS.glob("A320_2026-12-18_*.json")), key=lambda f: f.stat().st_mtime)
first = json.loads(src.read_text(encoding="utf8"))
newest = json.loads((ROOT / "data" / "a320_newest.json").read_text(encoding="utf8"))


def saved(run, parts):
    """Stands in for server.runs: the answers come from disk, so nothing is asked or paid for."""
    got = {n: newest["got"].get(n) or first["raw"][n] for n in parts}
    m = newest["meta"]
    return got, {"runs": min(len(a) for a in got.values()), "requests": first["requests"] + m["requests"],
                 "seconds": first["seconds"] + m["seconds"], "usd": round(first["usd"] + m["usd"], 4),
                 "tokens": max(first["tokens"], m["tokens"]), "cached": first["cached"] + m["cached"]}


server.runs, server.save = saved, lambda run: None
run = server.do_report(first["model"], first["date"], first["details"], first["engine"])
run.update(id=ID, first_go={SHORT: [len(a["in_force"]) for a in first["raw"][SHORT]]})
(server.RUNS / f"{ID}.json").write_text(json.dumps(run), encoding="utf8")
a = server.annotate(json.loads(json.dumps(run)))
f, links = a["report"]["in_force"], a["report"]["links"]
elac = next((i for i in f if i["ad"] == "2025-24-51"), None)
both = f + links
print(json.dumps({"src": src.name, "may_apply": len(f), "links": len(links), "lists": {k: [len(x.get("in_force", x.get("links"))) for x in v] for k, v in run["raw"].items()},
                  "tiers": {t: sum(i.get("tier") == t for i in f) for t in ("certain", "trust", "check", "doubt")},
                  "quotes_ok": round(100 * sum(bool(x.get("quote_ok")) for x in both) / len(both)), "search": a["search"],
                  "tokens": a["tokens"], "usd": a["usd"], "requests": a["requests"], "minutes": round(a["seconds"] / 60),
                  "elac": elac and {k: elac.get(k) for k in ("tier", "votes", "quote_ok", "why", "title")},
                  "elac_in_128k_window": "2025-24-51" in server.search_window(a),
                  "dial": {d["tokens"]: d["answers"] for d in a.get("dial", [])}}, indent=1, default=str))
