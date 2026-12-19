"""Five whole-aircraft questions, three methods, same model, same masked text.

  savant : every order issued up to the date, in one request
  search : the best BM25 matches for the aircraft that fit in 128K, one request
  loop   : read orders one at a time and write a short card for each, then compare all the cards in one 128K request

  python contest.py --dry-run        size and cost, no key
  python contest.py --cases 1        one aircraft first
  python contest.py --runs 3         full test; finished calls are skipped if you rerun
"""
import argparse, concurrent.futures as cf, json, os, sys, threading, time, urllib.error
from pathlib import Path
from run import MODEL, PRICE, Pacer, call, cost, render
from search import BM25, pack

DATA = Path(__file__).parent / "data"
TASK = """You are given FAA airworthiness orders, oldest first, each with a neutral ID and date. Every statement that one order replaces or changes another was removed, so you must work those out from the content.
For the aircraft and date in the question, return:
1. in_force: the IDs of every order that may apply to that model on that date. Include orders limited to certain serial or line numbers, or to certain installed parts, because those are not given. Leave out orders that a later order has replaced.
2. links: every pair where a newer order replaces an older one, or ends or changes a duty in it, and both cover this model. Being about a similar subject is not enough.
Be complete. Missing an order that applies is the worst mistake."""
LINK = {"type": "object", "additionalProperties": False, "required": ["newer", "older", "kind", "reason"],
        "properties": {"newer": {"type": "string"}, "older": {"type": "string"},
                       "kind": {"type": "string", "enum": ["replaced", "affected"]}, "reason": {"type": "string"}}}
ANSWER = {"name": "aircraft_answer", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["in_force", "links"],
    "properties": {"in_force": {"type": "array", "items": {"type": "string"}}, "links": {"type": "array", "items": LINK}}}}
CARD_TASK = """Summarise one FAA airworthiness order so that it can later be compared with hundreds of others to find which orders replace or change each other.
In at most 100 words give: the aircraft models and any serial or line limits, the system and exact part or location, the unsafe condition, each required action with its service bulletin number, and repeat intervals."""
CARD = {"name": "card", "strict": True, "schema": {"type": "object", "additionalProperties": False, "required": ["summary"],
                                                     "properties": {"summary": {"type": "string", "description": "The full summary text itself, in sentences or notes. Not a title."}}}}
MIN_CARD_WORDS = 40  # shorter replies were titles such as "AD summary", not summaries


def ask(case, docs, note=""):
    q = f"QUESTION\nAircraft: Boeing {case['model']} series. Date: {case['date']}. Which orders may apply on that date, and which orders replace or change each other?"
    return [{"role": "system", "content": TASK}, {"role": "user", "content": f"ORDERS{note}\n\n{render(docs)}\n\nEND OF ORDERS\n\n{q}"}]


def card_msgs(d):
    return [{"role": "system", "content": CARD_TASK}, {"role": "user", "content": d["text"]}]


def tokens(msgs):
    return sum(len(m["content"]) for m in msgs) // 4


class Client:
    def __init__(self, effort):
        self.key = os.environ.get("SUBQ_API_KEY") or sys.exit("SUBQ_API_KEY is not set. Use --dry-run to check everything without a key.")
        self.base = os.environ.get("SUBQ_BASE_URL", "https://api.subq.ai/v1")
        self.effort, self.pacer, self.lock, self.spent = effort, Pacer(), threading.Lock(), 0.0

    def __call__(self, msgs, schema, cache_key, max_tokens):
        for _ in range(5):
            with self.lock:
                self.pacer.wait(tokens(msgs) * 4 // 3)
            try:
                ans, usage = call(self.base, self.key, msgs, self.effort, cache_key, schema, max_tokens)
                with self.lock:
                    self.spent += cost(usage)
                return ans, usage
            except urllib.error.HTTPError as e:
                msg = e.read().decode("utf8", "ignore")[:200]
                if e.code not in (429, 500, 502, 503, 504):
                    raise SystemExit(f"API refused the request ({e.code}): {msg}")
                print(f"  {e.code}, waiting: {msg[:100]}")
                time.sleep(60 if e.code == 429 else 10)
            except (RuntimeError, OSError, ValueError, KeyError) as e:
                print("  retrying:", str(e)[:140])
                time.sleep(5)
        return None, {}


def get_card(client, msgs, label, max_tokens):
    """One checked summary. A reply that is only a title is asked for again."""
    for _ in range(6):
        ans, usage = client(msgs, CARD, label, max_tokens)
        if ans is None:
            return None, {}
        if len(ans["summary"].split()) >= MIN_CARD_WORDS:
            return {"card": ans["summary"]}, usage
    return None, {}


def make_cards(client, docs, path):
    """Cards are made once and reused, like an index. The loop pays for them in the cost table."""
    cards = {}
    if path.exists():
        cards = {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf8").splitlines())}
    todo, lock = [d for d in docs if d["id"] not in cards], threading.Lock()

    def one(d):
        ans, usage = get_card(client, card_msgs(d), "in-force-card", 16000)
        if ans is None:
            return
        with lock, path.open("a", encoding="utf8") as f:
            cards[d["id"]] = {"id": d["id"], "card": ans["card"], "usage": usage}
            f.write(json.dumps(cards[d["id"]]) + "\n")
            if len(cards) % 50 == 0:
                print(f"  {len(cards)} cards, ${client.spent:.2f}")

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(one, todo))
    return cards


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--arms", default="savant,search,loop")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--cases", type=int)
    p.add_argument("--effort", default="high", choices=["low", "high", "max"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", default=str(DATA / "aircraft_answers.jsonl"))
    a = p.parse_args()
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    cases = json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))[:a.cases]
    arms, bm = a.arms.split(","), BM25(docs)
    held = {c["case"]: [d for d in docs if d["date"] <= c["date"]] for c in cases}

    def found(c):
        query = f"This AD applies to The Boeing Company Model {c['model']} series airplanes, certificated in any category"
        return sorted(pack(bm, {"text": query, "date": c["date"] + "~"}), key=lambda d: d["id"])

    if a.dry_run:
        total = 0
        for arm in arms:
            if arm == "loop":
                need = held[max(held, key=lambda k: len(held[k]))]
                usd = (sum(tokens(card_msgs(d)) for d in need) * PRICE["in"] + len(need) * 1500 * PRICE["out"]) / 1e6
                sizes = [len(held[c["case"]]) * 175 for c in cases]
                print(f"loop    {len(need)} cards first, roughly ${usd:.2f}")
                total += usd
            else:
                sizes = [tokens(ask(c, held[c["case"]] if arm == "savant" else found(c))) for c in cases]
            usd = a.runs * sum(s * PRICE["in"] + 15000 * PRICE["out"] for s in sizes) / 1e6
            total += usd
            print(f"{arm:7} {len(sizes) * a.runs} aircraft answers, {min(sizes):,} to {max(sizes):,} tokens each, roughly ${usd:.2f}")
        print(f"total roughly ${total:.2f} at list price, with no caching assumed")
        return
    client, out = Client(a.effort), Path(a.out)
    done = set()
    if out.exists():
        done = {(r["arm"], r["run"], r["case"]) for r in map(json.loads, out.read_text(encoding="utf8").splitlines())}
    for run in range(1, a.runs + 1):
        for arm in arms:
            for c in cases:
                if (arm, run, c["case"]) in done:
                    continue
                ctx, note, extra = held[c["case"]], "", 0.0
                if arm == "search":
                    ctx = found(c)
                if arm == "loop":
                    cards = make_cards(client, ctx, out.parent / (out.stem + "_cards.jsonl"))
                    lost = [d["id"] for d in ctx if d["id"] not in cards]
                    if lost:
                        print(f"SKIPPED loop, {c['case']}: {len(lost)} cards missing, rerun to retry")
                        continue
                    ctx, note = [{**d, "text": cards[d["id"]]["card"]} for d in ctx], " (summaries)"
                    extra = sum(cost(cards[d["id"]]["usage"]) for d in ctx)
                msgs, t0 = ask(c, ctx, note), time.time()
                if arm == "loop" and tokens(msgs) > 128_000:
                    print(f"  note: cards take {tokens(msgs):,} tokens, over the 128K the loop is meant to use")
                ans, usage = client(msgs, ANSWER, "in-force-aircraft-" + arm, 64000)
                if ans is None:
                    print(f"FAILED {arm} {c['case']} (left out, rerun to retry)")
                    continue
                rec = {"arm": arm, "run": run, "case": c["case"], **ans, "usage": usage, "shown": len(ctx),
                       "seconds": round(time.time() - t0, 1), "usd": round(cost(usage) + extra, 4)}
                with out.open("a", encoding="utf8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"{arm:7} run {run} {c['case']}: {len(ans['in_force'])} in force, {len(ans['links'])} links, "
                      f"{usage.get('prompt_tokens', 0):,} tokens in, {rec['seconds']}s, total ${client.spent:.2f}")
    print(f"done, ${client.spent:.2f} at list price")


if __name__ == "__main__":
    main()
