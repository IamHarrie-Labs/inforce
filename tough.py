"""Two stronger rivals for Savant. Same model, same masked text, same five aircraft as contest.py.

  longcards : like the loop, but each card is as long as the 128K final request allows for that aircraft
  pairs     : no summaries. Each order is read in full next to its closest earlier orders, also in full
              (BM25, about 50K tokens). Code then joins the answers for each aircraft.

  python tough.py --dry-run
  python tough.py --cases 1
  python tough.py                    finished calls are skipped if you rerun
  python contest_score.py data/aircraft_answers.jsonl data/tough_answers.jsonl
"""
import argparse, concurrent.futures as cf, json, threading, time
from pathlib import Path
from contest import ANSWER, CARD, CARD_TASK, Client, ask, card_msgs, get_card, tokens
from run import PRICE, cost, render
from search import BM25, pack

DATA = Path(__file__).parent / "data"
CARD_BUDGET = 112_000       # tokens of cards in the final request, leaving room for the question and answer
TOKENS_PER_WORD = 1.6       # measured: 100-word cards came out at about 157 tokens each, ID line included
PAIR_CHARS = 200_000        # about 50K tokens of candidate orders per call
MODELS = ["737-100", "737-200", "737-300", "737-400", "737-500", "737-600", "737-700", "737-800", "737-900", "737-8", "737-9"]
PAIR_TASK = """You are given FAA airworthiness orders, oldest first, each with a neutral ID and date. Every statement that one order replaces or changes another was removed, so you must work that out from the content.
For the TARGET order return:
1. models: every Boeing 737 model it may cover, including when limited to certain serial or line numbers or installed parts. Count -200C as 737-200, -700C as 737-700, -900ER as 737-900. If it covers all 737s, list every model. If it covers no 737, return an empty list.
2. links: every EARLIER order shown that the target replaces, or whose duties it ends or changes in whole or in part. Being about a similar subject is not enough. Many targets have none."""
PAIR = {"name": "pair_answer", "strict": True, "schema": {
    "type": "object", "additionalProperties": False, "required": ["models", "links"], "properties": {
        "models": {"type": "array", "items": {"type": "string", "enum": MODELS}},
        "links": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["older", "kind", "reason"],
                  "properties": {"older": {"type": "string"}, "kind": {"type": "string", "enum": ["replaced", "affected"]},
                                 "reason": {"type": "string"}}}}}}}


def words_for(n):
    return int(CARD_BUDGET / n / TOKENS_PER_WORD)


def long_card_msgs(d, words):
    assert "In at most 100 words" in CARD_TASK
    task = CARD_TASK.replace("In at most 100 words", f"In at most {words} words, using the space to keep detail,")
    return [{"role": "system", "content": task}, {"role": "user", "content": d["text"]}]


def pair_msgs(d, near):
    return [{"role": "system", "content": PAIR_TASK},
            {"role": "user", "content": f"EARLIER ORDERS\n\n{render(near)}\n\nEND OF EARLIER ORDERS\n\nTARGET\n[{d['id']} | {d['date']}]\n{d['text']}"}]


def read_jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf8").splitlines()] if path.exists() else []


def batch(client, jobs, path, schema, max_tokens, label):
    """Run (key, messages) jobs, six at a time, saving each answer as it arrives."""
    have, lock = {r["key"]: r for r in read_jsonl(path)}, threading.Lock()
    todo = [(k, make) for k, make in jobs if k not in have]
    count = [0]

    def one(job):
        key, make = job
        ans, usage = (get_card(client, make(), "in-force-" + label, max_tokens) if schema is CARD
                      else client(make(), schema, "in-force-" + label, max_tokens))
        if ans is None:
            return
        with lock, path.open("a", encoding="utf8") as f:
            have[key] = {"key": key, **ans, "usage": usage}
            f.write(json.dumps(have[key]) + "\n")
            count[0] += 1
            if count[0] % 50 == 0:
                print(f"  {label}: {count[0]} of {len(todo)}, ${client.spent:.2f}", flush=True)

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(one, todo))
    return have


def join(case, held, answers):
    """Plain code turns the per-order answers into an answer for one aircraft."""
    got = {d["id"]: answers[d["id"]] for d in held}
    mine = {i for i, a in got.items() if case["model"] in a["models"]}
    dead = {l["older"] for a in got.values() for l in a["links"] if l["kind"] == "replaced"}
    links = [{"newer": i, **l} for i, a in got.items() for l in a["links"] if i in mine and l["older"] in mine]
    return {"in_force": sorted(mine - dead), "links": links}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--arms", default="longcards,pairs")
    p.add_argument("--cases", type=int)
    p.add_argument("--effort", default="high", choices=["low", "high", "max"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", default=str(DATA / "tough_answers.jsonl"))
    a = p.parse_args()
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    cases = json.loads((DATA / "aircraft.json").read_text(encoding="utf8"))[:a.cases]
    arms, bm, out = a.arms.split(","), BM25(docs), Path(a.out)
    held = {c["case"]: [d for d in docs if d["date"] <= c["date"]] for c in cases}
    everyone = max(held.values(), key=len)
    near = lambda d: sorted(pack(bm, d, PAIR_CHARS), key=lambda x: x["id"])

    if a.dry_run:
        total = 0
        if "longcards" in arms:
            calls = sum(len(h) for h in held.values())
            usd = (sum(tokens(card_msgs(d)) for h in held.values() for d in h) * PRICE["in"] + calls * 1700 * PRICE["out"]
                   + len(cases) * (CARD_BUDGET * PRICE["in"] + 25000 * PRICE["out"])) / 1e6
            total += usd
            print(f"longcards {calls} cards of {', '.join(str(words_for(len(h))) for h in held.values())} words, {len(cases)} answers, roughly ${usd:.2f}")
        if "pairs" in arms:
            size = [tokens(pair_msgs(d, near(d))) for d in everyone]
            usd = (sum(size) * PRICE["in"] + len(size) * 3000 * PRICE["out"]) / 1e6
            total += usd
            print(f"pairs     {len(size)} calls, about {sum(size) // len(size):,} tokens each, roughly ${usd:.2f}")
            seen = {d["id"]: {x["id"] for x in near(d)} for d in everyone}
            links = {tuple(l) for c in cases for l in c["links"]}
            print(f"          the older order is in view for {sum(o in seen[n] for n, o in links)} of {len(links)} true links")
        print(f"total roughly ${total:.2f} at list price")
        return

    client = Client(a.effort)
    done = {(r["arm"], r["case"]) for r in read_jsonl(out)}
    side = lambda name: out.parent / f"{out.stem}_{name}.jsonl"

    def save(arm, case, ans, usage, shown, secs, usd):
        with out.open("a", encoding="utf8") as f:
            f.write(json.dumps({"arm": arm, "run": 1, "case": case["case"], **ans, "usage": usage, "shown": shown,
                                "seconds": round(secs, 1), "usd": round(usd, 4)}) + "\n")
        print(f"{arm} {case['case']}: {len(ans['in_force'])} in force, {len(ans['links'])} links, total ${client.spent:.2f}", flush=True)

    if "longcards" in arms:
        for c in cases:
            if ("longcards", c["case"]) in done:
                continue
            h, w = held[c["case"]], words_for(len(held[c["case"]]))
            jobs = [(f"{c['case']}|{d['id']}", lambda d=d: long_card_msgs(d, w)) for d in h]
            cards = batch(client, jobs, side("cards"), CARD, 16000, "longcards")
            lost = [k for k, _ in jobs if k not in cards]
            if lost:
                print(f"SKIPPED longcards {c['case']}: {len(lost)} cards missing, rerun to retry")
                continue
            mine = [cards[k] for k, _ in jobs]
            msgs, t0 = ask(c, [{**d, "text": r["card"]} for d, r in zip(h, mine)], " (summaries)"), time.time()
            if tokens(msgs) > 128_000:
                print(f"  note: final request is about {tokens(msgs):,} tokens, over 128K. This favours the rival, so it is kept.")
            ans, usage = client(msgs, ANSWER, "in-force-longcards-final", 64000)
            if ans is None:
                print(f"FAILED longcards {c['case']}, rerun to retry")
                continue
            save("longcards", c, ans, usage, len(h), time.time() - t0, cost(usage) + sum(cost(r["usage"]) for r in mine))
    if "pairs" in arms:
        jobs = [(d["id"], lambda d=d: pair_msgs(d, near(d))) for d in everyone]
        ans = batch(client, jobs, side("pairs"), PAIR, 32000, "pairs")
        for c in cases:
            if ("pairs", c["case"]) in done:
                continue
            h = held[c["case"]]
            lost = [d["id"] for d in h if d["id"] not in ans]
            if lost:
                print(f"SKIPPED pairs {c['case']}: {len(lost)} orders missing, rerun to retry")
                continue
            save("pairs", c, join(c, h, ans), {}, len(h), 0, sum(cost(ans[d["id"]]["usage"]) for d in h))
    print(f"done, ${client.spent:.2f} at list price")


if __name__ == "__main__":
    main()
