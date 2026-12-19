"""Ask the same question two ways and save every answer.

  savant : the whole corpus in one request (cached after the first call)
  search : the best BM25 matches that fit in 128K, same model, same question

  python run.py --dry-run            size and cost, no key, no calls
  python run.py --limit 6            small first run
  python run.py --runs 3             full test; finished calls are skipped if you rerun
"""
import argparse, collections, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from search import BM25, pack

DATA = Path(__file__).parent / "data"
MODEL = "subq-savant-1.4"
PRICE = {"in": 0.10, "cached": 0.01, "out": 0.50}  # USD per million tokens
TOKENS_PER_MIN = 4_500_000  # account limit is 5M
SYSTEM = """You are given FAA airworthiness directives, oldest first, each with a neutral ID and date. All cross-references between them were removed.
For the TARGET directive, find every EARLIER directive in the collection that the target replaces, or whose duties it ends or changes in whole or in part.
Being about a similar subject is not enough: the older duty must actually be replaced, ended or changed by the target. Many targets have none. In that case return an empty list.
For each link give the ID, the kind ("replaced" or "affected"), and a one-sentence reason."""
SCHEMA = {"name": "links", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["links"], "properties": {"links": {
        "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "kind", "reason"],
                                   "properties": {"id": {"type": "string"}, "kind": {"type": "string", "enum": ["replaced", "affected"]},
                                                  "reason": {"type": "string"}}}}}}}


def render(docs):
    return "\n\n".join(f"[{d['id']} | {d['date']}]\n{d['text']}" for d in docs)


def messages(docs, target):
    # the target goes last in both arms, so the large prefix stays identical and cacheable
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "COLLECTION\n\n" + render(docs) + "\n\nEND OF COLLECTION"
             + f"\n\nTARGET\n[{target['id']} | {target['date']}]\n{target['text']}\n\nWhich earlier directives does {target['id']} replace or affect?"}]


class Pacer:
    """Keeps input tokens under the per-minute limit."""
    def __init__(self):
        self.q = collections.deque()

    def wait(self, n):
        while True:
            now = time.time()
            while self.q and now - self.q[0][0] > 60:
                self.q.popleft()
            if not self.q or sum(x[1] for x in self.q) + n <= TOKENS_PER_MIN:
                self.q.append((now, n))
                return
            time.sleep(1)


def call(base, key, msgs, effort, cache_key, schema=SCHEMA, max_tokens=32000):
    body = {"model": MODEL, "messages": msgs, "reasoning_effort": effort, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, "response_format": {"type": "json_schema", "json_schema": schema},
            "prompt_cache_key": cache_key}
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key,
                                          "User-Agent": "in-force/0.1"})
    text, usage, finish = [], None, None
    with urllib.request.urlopen(req, timeout=900) as r:
        for line in r:
            line = line.decode("utf8").strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            ev = json.loads(line[5:])
            if ev.get("error"):
                raise RuntimeError(str(ev["error"])[:300])
            usage = ev.get("usage") or usage
            for c in ev.get("choices", []):
                text.append((c.get("delta") or {}).get("content") or "")
                finish = c.get("finish_reason") or finish
    if finish != "stop":
        raise RuntimeError(f"incomplete answer (finish_reason={finish})")
    return json.loads("".join(text)), usage or {}


def cost(u):
    cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    return ((u.get("prompt_tokens", 0) - cached) * PRICE["in"] + cached * PRICE["cached"]
            + u.get("completion_tokens", 0) * PRICE["out"]) / 1e6


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--arms", default="savant,search")
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--limit", type=int)
    a.add_argument("--effort", default="high", choices=["low", "high", "max"])
    a.add_argument("--dry-run", action="store_true")
    a.add_argument("--out", default=str(DATA / "answers.jsonl"))
    a = a.parse_args()
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    targets = json.loads((DATA / "targets.json").read_text(encoding="utf8"))[:a.limit]
    by, bm = {d["id"]: d for d in docs}, BM25(docs)
    arms = a.arms.split(",")
    if a.dry_run:
        total = 0
        for arm in arms:
            sizes = [sum(len(m["content"]) for m in messages(docs if arm == "savant" else
                     sorted(pack(bm, by[t["id"]]), key=lambda d: d["id"]), by[t["id"]])) // 4 for t in targets]
            if arm == "savant":
                inp = sizes[0] * PRICE["in"] + sum(sizes[1:]) * PRICE["cached"]
            else:
                inp = sum(sizes) * PRICE["in"]
            usd = a.runs * (inp + len(sizes) * 4000 * PRICE["out"]) / 1e6
            total += usd
            print(f"{arm:7} {len(sizes) * a.runs} calls, about {sum(sizes) // len(sizes):,} tokens each, roughly ${usd:.2f}")
        print(f"total roughly ${total:.2f}, assuming caching works and 4,000 output tokens per answer")
        return
    key = os.environ.get("SUBQ_API_KEY")
    if not key:
        sys.exit("SUBQ_API_KEY is not set. Use --dry-run to check everything without a key.")
    base = os.environ.get("SUBQ_BASE_URL", "https://api.subq.ai/v1")
    out, done = Path(a.out), set()
    if out.exists():
        done = {(r["arm"], r["run"], r["id"]) for r in map(json.loads, out.read_text(encoding="utf8").splitlines())}
    pacer, spent, failed = Pacer(), 0, 0
    for run in range(1, a.runs + 1):
        for arm in arms:
            for t in targets:
                if (arm, run, t["id"]) in done:
                    continue
                d = by[t["id"]]
                ctx = docs if arm == "savant" else sorted(pack(bm, d), key=lambda x: x["id"])
                msgs = messages(ctx, d)
                for attempt in range(4):
                    pacer.wait(sum(len(m["content"]) for m in msgs) // 3)
                    t0 = time.time()
                    try:
                        ans, usage = call(base, key, msgs, a.effort, "in-force-" + (arm if arm == "savant" else t["id"]))
                        links = ans["links"]
                        break
                    except urllib.error.HTTPError as e:
                        msg = e.read().decode("utf8", "ignore")[:300]
                        if e.code not in (429, 500, 502, 503, 504):
                            sys.exit(f"API refused the request ({e.code}): {msg}")
                        print(f"  {e.code}, waiting: {msg[:120]}")
                        time.sleep(60 if e.code == 429 else 10)
                    except (RuntimeError, OSError, ValueError, KeyError) as e:
                        print("  retrying:", str(e)[:160])
                        time.sleep(5)
                else:
                    failed += 1
                    print(f"FAILED {arm} {t['id']} (left out, rerun to retry)")
                    continue
                spent += cost(usage)
                rec = {"arm": arm, "run": run, "id": t["id"], "links": links, "usage": usage,
                       "seconds": round(time.time() - t0, 1), "shown": len(ctx)}
                with out.open("a", encoding="utf8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"{arm:7} run {run} {t['id']} {[x['id'] for x in links]} gold {t['gold']} {rec['seconds']}s ${spent:.2f}")
    print(f"done, ${spent:.2f} at list price, {failed} failed")


if __name__ == "__main__":
    main()
