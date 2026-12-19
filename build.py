"""Turn the raw directives into a masked corpus plus an answer key.

Answer key, taken from the FAA's own words:
  replaced : older ADs listed as removed in the "39.13 [Amended]" instruction
  affected : older ADs that stay on the books but lose or change a duty
             ("This AD affects AD X", "... terminates the requirements of AD X")

Masking is applied to EVERY document, so a masked passage is not itself a clue:
  * each AD gets a neutral ID (D0001...), all AD / amendment / docket / FR numbers are removed
  * sentences that state a replacement or termination are deleted
  * "(the effective date of AD X)" dates are removed, because they match the older document exactly
"""
import json, random, re
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
NUM = r"(?:19|20)?\d{2}-\d{2}-\d{2}(?:\s?R\d)?"
REF = re.compile(r"(?<![\d-])" + NUM + r"(?![\d-])")
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
SENT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(])")
N_REPLACED, N_AFFECTED, N_CONTROL = 30, 30, 20


def canon(n):
    n = re.sub(r"\s", "", n)
    if re.match(r"\d{2}-", n):
        n = ("19" if int(n[:2]) > 50 else "20") + n
    return n


def clean(t):
    t = re.sub(r"\[\[Page \d+\]\]", " ", t)
    t = re.sub(r"-\s+(?=\d)", "-", t)
    return re.sub(r"\s+", " ", t)


def split_doc(t):
    """Return (preamble, instruction, rule): the rule text starts at paragraph (a) of the new AD."""
    i = t.find("39.13 [Amended]")
    if i < 0:
        return None
    # older notices put "Applicability:" before paragraph (a), so take whichever comes first
    m = re.search(r"\(a\) |Applicability: ", t[i:]) or re.search(r"Compliance: ", t[i:])
    if not m:
        return None
    return t[:i], t[i:i + m.start()], t[i + m.start():]


def labels(own, instr, rule):
    """Strict links go in the key. "doubtful" only keeps a directive from being used as a control."""
    replaced = {canon(x) for x in REF.findall(instr)}
    affected, doubtful = set(), set()
    for s in SENT.split(rule):
        refs = {canon(x) for x in REF.findall(s)}
        if not refs:
            continue
        if re.search(r"This AD (?:supersedes|replaces)", s):
            replaced |= refs
            continue
        doubtful |= refs
        if re.search(r"\bAMOC|alternative method", s, re.I):
            continue
        if "This AD affects" in s:
            affected |= refs
        # direction matters: the older AD must come AFTER the verb ("... terminates the requirements of AD X")
        for m in re.finditer(r"\bterminates? |Terminating Action for AD ", s):
            affected |= {canon(x) for x in REF.findall(s[m.start():])}
    replaced -= {own}
    affected -= replaced | {own}
    return replaced, affected, doubtful - {own}


def mask(t):
    out = []
    for s in SENT.split(t):
        if re.search(r"supersed|\bremoving\b|replaces? (?:AD|airworthiness)|This AD affects|retain|restate", s, re.I):
            continue
        if re.search(r"terminat|no longer required|affected AD", s, re.I) and (REF.search(s) or "affected AD" in s):
            continue
        out.append(s)
    t = " ".join(out)
    # the "Affected ADs" paragraph (including "None") would reveal which targets are controls
    t = re.sub(r"(?:Affected ADs?|\(b\) (?:Affected|None)).{0,4000}?(?=\(c\) |Applicability)", " ", t)
    t = re.sub(r"Affected ADs", "[REF]", t)
    t = re.sub(MONTH + r" \d{1,2}, \d{4},? \((?:the )?effective date of[^)]*\)", "[DATE]", t)
    t = re.sub(r"\(?\b\d{2} FR \d+(?:, " + MONTH + r" \d{1,2}, \d{4})?\)?", "[REF]", t)
    t = re.sub(r"(?:Amendment )?39-\d{4,5}", "[REF]", t)
    t = re.sub(r"(?:Docket|Directorate Identifier|Product Identifier|Project Identifier)[^;.\]]{0,60}", "[REF]", t)
    t = re.sub(r"FAA-\d{4}-\d{3,5}|\d{4}-NM-\d+-AD|(?:MCAI|AD)-\d{4}-\d+-[A-Z]", "[REF]", t)
    return REF.sub("[REF]", t)


def main():
    index = json.loads((DATA / "index.json").read_text(encoding="utf8"))
    docs, skipped = {}, {"correction": 0, "unparsed": [], "duplicate": 0}
    for r in index:
        if "correction" in (r["action"] or "").lower():
            skipped["correction"] += 1
            continue
        t = clean((DATA / "docs" / (r["document_number"] + ".txt")).read_text(encoding="utf8"))
        own = re.search(r"39-\d{4,5};? (?:AD )?(" + NUM + ")", t)
        parts = split_doc(t)
        if not own or not parts:
            skipped["unparsed"].append(r["document_number"])
            continue
        ad = canon(own.group(1))
        if ad in docs:
            skipped["duplicate"] += 1
            continue
        pre, instr, rule = parts
        summ = re.search(r"SUMMARY: (.*?)(?:DATES:|EFFECTIVE DATE)", pre)
        rep, aff, doubt = labels(ad, instr, rule)
        rule = re.split(r"Issued in |\(\w\) (?:Alternative Methods of Compliance|Material Incorporated by Reference|Related Information)", rule)[0]
        docs[ad] = {"ad": ad, "fr": r["document_number"], "url": r["html_url"], "date": r["publication_date"],
                    "replaced": sorted(rep), "affected": sorted(aff),
                    "clean": not doubt and not re.search(r"supersed", t, re.I),
                    "text": mask((summ.group(1) if summ else "") + " RULE: " + rule)}
    order = sorted(docs.values(), key=lambda d: (d["date"], d["ad"]))
    for i, d in enumerate(order, 1):
        d["id"] = f"D{i:04d}"
    ids = {d["ad"]: d["id"] for d in order}
    when = {d["ad"]: d["date"] for d in order}
    for d in order:
        for k in ("replaced", "affected"):
            d[k + "_in"] = [ids[x] for x in d[k] if x in ids and when[x] < d["date"]]
    rnd = random.Random(737)
    has_r = [d for d in order if d["replaced_in"]]
    has_a = [d for d in order if d["affected_in"] and not d["replaced_in"]]
    # a control's rule text names no older AD at all, and the notice never mentions superseding one
    none = [d for d in order if not d["replaced"] and not d["affected"] and d["clean"] and d["date"] > "2005"]
    pick = {"replaced": rnd.sample(has_r, min(N_REPLACED, len(has_r))),
            "affected": rnd.sample(has_a, min(N_AFFECTED, len(has_a))),
            "control": rnd.sample(none, min(N_CONTROL, len(none)))}
    targets = [{"id": d["id"], "kind": k, "gold": sorted(set(d["replaced_in"] + d["affected_in"])),
                "replaced": d["replaced_in"], "affected": d["affected_in"]} for k, v in pick.items() for d in v]
    rnd.shuffle(targets)
    leaks = [d["id"] for d in order if REF.search(d["text"]) or re.search(r"supersed|39-\d{5}|Affected ADs", d["text"], re.I)]
    (DATA / "corpus.json").write_text(json.dumps(order, indent=1), encoding="utf8")
    (DATA / "targets.json").write_text(json.dumps(targets, indent=1), encoding="utf8")
    size = sum(len(d["text"]) for d in order)
    print(f"{len(order)} directives kept, about {size // 4:,} tokens; skipped {skipped}")
    print(f"answer key available: {len(has_r)} with replaced links, {len(has_a)} with only affected links, {len(none)} controls")
    print("chosen:", {k: len(v) for k, v in pick.items()}, "| gold links:", sum(len(t["gold"]) for t in targets))
    print("leak check:", "PASS" if not leaks else f"FAIL {leaks[:10]}")


if __name__ == "__main__":
    main()
