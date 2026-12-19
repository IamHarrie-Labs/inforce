"""Plain BM25 search: the baseline Savant has to beat."""
import collections, json, math, re
from pathlib import Path

DATA = Path(__file__).parent / "data"
TOK = re.compile(r"[a-z0-9][a-z0-9.\-]*[a-z0-9]|[a-z0-9]")


def words(t):
    return TOK.findall(t.lower())


class BM25:
    def __init__(self, docs, k=1.5, b=0.75):
        self.docs, self.k, self.b = docs, k, b
        self.tf = [collections.Counter(words(d["text"])) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / len(docs)
        df = collections.Counter(w for c in self.tf for w in c)
        self.idf = {w: math.log(1 + (len(docs) - n + .5) / (n + .5)) for w, n in df.items()}

    def rank(self, query, before):
        """Earlier documents only, best first. The query is the whole newer directive."""
        q, out = set(words(query)), []
        for d, c, n in zip(self.docs, self.tf, self.len):
            if d["date"] < before:
                s = sum(self.idf[w] * c[w] * (self.k + 1) / (c[w] + self.k * (1 - self.b + self.b * n / self.avg))
                        for w in q if w in c)
                out.append((s, d))
        return [d for _, d in sorted(out, key=lambda x: -x[0])]


BUDGET_CHARS = 400_000  # about 115K tokens of documents, leaving room in 128K for the question and answer


def pack(bm, target, budget=BUDGET_CHARS):
    """The best-ranked earlier directives that fit in a 128K request."""
    out, used = [], 0
    for d in bm.rank(target["text"], target["date"]):
        if used + len(d["text"]) > budget:
            break
        out.append(d)
        used += len(d["text"])
    return out


if __name__ == "__main__":
    docs = json.loads((DATA / "corpus.json").read_text(encoding="utf8"))
    targets = json.loads((DATA / "targets.json").read_text(encoding="utf8"))
    by, bm = {d["id"]: d for d in docs}, BM25(docs)
    ranks = collections.defaultdict(list)
    for t in targets:
        order = [d["id"] for d in bm.rank(by[t["id"]]["text"], by[t["id"]]["date"])]
        for kind in ("replaced", "affected"):
            ranks[kind] += [order.index(g) + 1 for g in t[kind]]
    print("How often search alone puts the right older directive near the top:")
    for kind, r in ranks.items():
        print(f"  {kind:9} {len(r):3} links | " + " | ".join(f"top {k}: {sum(x <= k for x in r) / len(r):.0%}" for k in (1, 5, 10, 25, 50))
              + f" | worst rank {max(r)}")
    seen = collections.Counter()
    packed = []
    for t in targets:
        got = {d["id"] for d in pack(bm, by[t["id"]])}
        packed.append(len(got))
        for kind in ("replaced", "affected"):
            seen[kind] += sum(g in got for g in t[kind])
            seen[kind + "_all"] += len(t[kind])
    tot = (seen["replaced"] + seen["affected"]) / (seen["replaced_all"] + seen["affected_all"])
    print(f"A 128K request holds {sum(packed) / len(packed):.0f} directives on average. Correct answer is inside it for:")
    for kind in ("replaced", "affected"):
        print(f"  {kind:9} {seen[kind]}/{seen[kind + '_all']}")
    print(f"  overall   {tot:.0%}, so reading everything can add at most {1 - tot:.0%} through coverage alone")
