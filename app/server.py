"""In Force: ask the whole Boeing 737 airworthiness-directive history about one aircraft, in one Savant request.

Code does what code can prove: dates, supersessions the FAA states outright, and whether every quote
Savant gives really appears in the directive. Savant does what needs the whole history at once: which
directives apply to this aircraft, links nobody stated, and follow-up questions on the cached history.

  python app/server.py              then open http://127.0.0.1:8737
  SUBQ_API_KEY must be set for live questions. Saved runs work without it.
"""
import base64, collections, hashlib, http.client, json, os, random, re, sys, threading, time, urllib.error, uuid
from concurrent.futures import ThreadPoolExecutor as ThreadPool
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import build                                    # noqa: E402  (parsing helpers from the benchmark)
from run import call, cost                      # noqa: E402

DATA, RUNS = ROOT.parent / "data", ROOT / "runs"
RUNS.mkdir(exist_ok=True)
MODELS = ["737-100", "737-200", "737-300", "737-400", "737-500", "737-600", "737-700", "737-800", "737-900"]
A320_MODELS = ["A318", "A319", "A320", "A321"]
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

# ---------------------------------------------------------------- corpus (real text, nothing hidden)

ENGINES = {"737-100": "JT8D", "737-200": "JT8D", "737-300": "CFM56-3", "737-400": "CFM56-3", "737-500": "CFM56-3",
           "737-600": "CFM56-7B", "737-700": "CFM56-7B", "737-800": "CFM56-7B", "737-900": "CFM56-7B",
           "A318": "CFM56-5", "A319": "CFM56-5", "A320": "CFM56-5", "A321": "CFM56-5"}
FLEET_ENGINES = {"737": ["JT8D", "CFM56-3", "CFM56-7B", "LEAP-1B"], "A320": ["CFM56-5", "V2500", "LEAP-1A", "PW1100G"]}
fleet_of = lambda run: "A320" if str(run.get("model", "")).startswith("A3") else "737"


def load_corpus(path=None, index="index.json", engines="index_engines.json"):
    """Airframe directives (index*.json) and engine directives for the fleet's engine families (index*_engines.json)."""
    path = path or ROOT / "corpus_full.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    docs = {}
    rows = [{**r, "kind": "airframe"} for r in json.loads((DATA / index).read_text(encoding="utf8"))]
    if (DATA / engines).exists():
        rows += [{**r, "kind": "engine"} for r in json.loads((DATA / engines).read_text(encoding="utf8"))]
    for r in rows:
        if "correction" in (r["action"] or "").lower():
            continue
        t = build.clean((DATA / "docs" / (r["document_number"] + ".txt")).read_text(encoding="utf8"))
        own, parts = re.search(r"39-\d{4,5};? (?:AD )?(" + build.NUM + ")", t), build.split_doc(t)
        if not own or not parts:
            continue
        ad = build.canon(own.group(1))
        if ad in docs:
            continue
        pre, instr, rule = parts
        rep, aff, _ = build.labels(ad, instr, rule)
        summ = re.search(r"SUMMARY: (.*?)(?:DATES:|EFFECTIVE DATE)", pre)
        rule = re.split(r"Issued in |\(\w\) (?:Alternative Methods of Compliance|Material Incorporated by Reference|Related Information)", rule)[0]
        title = re.search(r"Airworthiness Directives; (.*?) AGENCY", pre)
        docs[ad] = {"ad": ad, "date": r["publication_date"], "url": r["html_url"], "title": title.group(1).strip() if title else "",
                    "kind": r["kind"], "engines": r.get("engines", []),
                    "stated_replaces": sorted(rep), "stated_affects": sorted(aff),
                    "text": (summ.group(1) if summ else "") + " RULE: " + rule}
    out = sorted(docs.values(), key=lambda d: (d["date"], d["ad"]))
    path.write_text(json.dumps(out), encoding="utf8")
    return out


CORPUS = load_corpus()                  # the Boeing 737 history
FLEETS = {"737": CORPUS}
if (DATA / "index_a320.json").exists():  # the Airbus A320 family history, if downloaded (fetch_a320.py)
    FLEETS["A320"] = load_corpus(ROOT / "corpus_a320.json", "index_a320.json", "index_a320_engines.json")
    MODELS = MODELS + A320_MODELS
BY_AD = {d["ad"]: d for c in FLEETS.values() for d in c}   # AD numbers are unique across the FAA

# ---------------------------------------------------------------- prompts

SYSTEMS = {"737": "the Boeing 737 airframe and for every engine family fitted to 737s (Pratt & Whitney JT8D, CFM56-3, CFM56-7B, LEAP-1B)",
           "A320": "the Airbus A318, A319, A320 and A321 airframe and for every engine family fitted to them (CFM56-5, IAE V2500, CFM LEAP-1A, Pratt & Whitney PW1100G)"}
SYSTEM = """You are an aircraft maintenance records assistant. You are given every FAA airworthiness directive (AD) for FLEET, issued up to a date, oldest first. Each is headed with its AD number, date and whether it is an airframe or engine AD. Engine ADs apply only if that engine family is fitted.
Work only from these directives. Quote them exactly. Never invent an AD number."""
FORCE = """For the aircraft below, return in_force: every AD that may apply to this aircraft on the date and has not been replaced by a later AD on or before the date. Include ADs limited to certain line numbers, serial numbers or installed parts unless the details given rule them out; say why in "why", in one short sentence. For "quote", copy 6 to 25 words exactly from that AD's applicability or summary.
Missing an AD that applies is the worst mistake."""
LINKS = """For the aircraft below, return:
1. links: every pair where a newer AD replaces an older one, or ends or changes a duty in it, and both may apply to this aircraft. "newer" is the AD with the later date. For "quote", copy 6 to 25 words exactly from the NEWER AD that shows the link. Keep "reason" to one short sentence.
2. watch: up to 8 short points a maintenance planner should check first, each naming its AD numbers."""
AUDIT = """Below the directives is the operator's AD status sheet for this aircraft: the ADs they track as applicable. Audit it against the directives and report every problem:
- missing: an AD that may apply to this aircraft, is in force on the date and is not on the sheet. Include ADs limited to line numbers, serial numbers or installed parts unless the details rule them out.
- superseded: an AD on the sheet that a later AD, issued on or before the date, replaced. Name the replacing AD in "replaced_by".
- not_applicable: an AD on the sheet that does not cover this aircraft.
For "quote", copy 6 to 25 words exactly from the AD named in "ad" that supports the finding. Report only problems. Missing an applicable AD is the worst mistake."""
AUDIT_SCHEMA = {"name": "audit", "strict": True, "schema": {"type": "object", "additionalProperties": False, "required": ["findings"],
                "properties": {"findings": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                    "required": ["ad", "issue", "replaced_by", "quote", "reason"],
                    "properties": {"ad": {"type": "string"}, "issue": {"type": "string", "enum": ["missing", "superseded", "not_applicable"]},
                                   "replaced_by": {"type": "string"}, "quote": {"type": "string"}, "reason": {"type": "string"}}}}}}}
RUNS_PER_ANSWER = 3                     # run 1 reads the history; runs 2 and 3 reuse it from the cache
ITEM = {"type": "object", "additionalProperties": False, "required": ["ad", "why", "quote"],
        "properties": {"ad": {"type": "string"}, "why": {"type": "string"}, "quote": {"type": "string"}}}
LINK = {"type": "object", "additionalProperties": False, "required": ["newer", "older", "kind", "quote", "reason"],
        "properties": {"newer": {"type": "string"}, "older": {"type": "string"}, "kind": {"type": "string", "enum": ["replaced", "affected"]},
                       "quote": {"type": "string"}, "reason": {"type": "string"}}}
MISSING = """Below the directives is the operator's AD status sheet for this aircraft: the ADs they track as applicable.
Report only ADs that are MISSING from the sheet: an AD that may apply to this aircraft, is in force on the date and is not on the sheet. Include ADs limited to line numbers, serial numbers or installed parts unless the details rule them out. Use issue "missing" and leave "replaced_by" empty.
For "quote", copy 6 to 25 words exactly from the AD named in "ad" that shows it applies. Missing an applicable AD is the worst mistake."""
ON_SHEET = """Below the directives is the operator's AD status sheet for this aircraft: the ADs they track as applicable.
Check only the ADs that ARE on the sheet, and report each one that is wrong there:
- superseded: a later AD, issued on or before the date, replaced it. Name the replacing AD in "replaced_by".
- not_applicable: it does not cover this aircraft, including engine ADs for an engine family that is not fitted.
For "quote", copy 6 to 25 words exactly from the AD named in "ad" (or the replacing AD) that supports the finding. Report only problems."""
PART_SIZE = 3                           # airframe history is asked about in this many date ranges, plus one for engine ADs
SPLIT_NEWEST = {"A320": 5}             # the newest range asked in smaller pieces: as one question, 3 A320 runs listed 22, 44 and 16 ADs


def scopes(run):
    """Narrow questions over the same whole history. Each request still reads every directive (from the cache), but
    lists only one slice, so long lists are not cut short. Slices: airframe ADs in date ranges of equal size, then engine ADs."""
    docs = [d for d in history(run["date"], fleet_of(run))[0] if d.get("kind", "airframe") == "airframe"]
    total, acc, cuts = sum(len(d["text"]) for d in docs), 0, []
    for d in docs:
        acc += len(d["text"])
        if len(cuts) < PART_SIZE - 1 and acc >= total * (len(cuts) + 1) / PART_SIZE:
            cuts.append(d["date"])
    n = SPLIT_NEWEST.get(fleet_of(run), 1)
    newest = [d for d in docs if cuts and d["date"] > cuts[-1]]
    size, acc, more = sum(len(d["text"]) for d in newest), 0, []
    for d in newest:
        acc += len(d["text"])
        if len(more) < n - 1 and acc >= size * (len(more) + 1) / n:
            more.append(d["date"])
    edges = [docs[0]["date"]] + cuts + more + [run["date"]]
    spans = [f"{a[:4]} to {b[:4]}" for a, b in zip(edges, edges[1:])]
    out = []
    for k in range(len(edges) - 1):
        lo, hi = edges[k], edges[k + 1]
        first = k == 0
        span = spans[k] if spans.count(spans[k]) == 1 else f"{lo} to {hi}"
        out.append((f"airframe {span}",
                    f"FOR THIS ANSWER, list only AIRFRAME ADs issued {'from ' + lo if first else 'after ' + lo} up to and including {hi}. "
                    "Use the whole history to judge whether each was later replaced.",
                    (lambda lo, hi, first: lambda ad: ad in BY_AD and BY_AD[ad].get("kind", "airframe") == "airframe"
                     and (lo <= BY_AD[ad]["date"] if first else lo < BY_AD[ad]["date"]) and BY_AD[ad]["date"] <= hi)(lo, hi, first)))
    out.append(("engine", "FOR THIS ANSWER, list only ENGINE ADs, and only for the engine family fitted.",
                lambda ad: BY_AD.get(ad, {}).get("kind") == "engine"))
    return out


def merge(voted_parts, key_of):
    """Each part was voted on its own runs. An item a part listed outside its own slice is kept only if no part owns it."""
    best = {}
    for items in voted_parts:
        for it in items:
            k = key_of(it)
            if k not in best or it["votes"] > best[k]["votes"]:
                best[k] = it
    order = {"certain": 0, "trust": 1, "single": 2, "check": 2, "doubt": 3}
    return sorted(best.values(), key=lambda x: (order[x["tier"]], x.get("ad") or x.get("newer") or ""))


FORCE_SCHEMA = {"name": "in_force", "strict": True, "schema": {"type": "object", "additionalProperties": False,
                "required": ["in_force"], "properties": {"in_force": {"type": "array", "items": ITEM}}}}
LINKS_SCHEMA = {"name": "links", "strict": True, "schema": {"type": "object", "additionalProperties": False,
                "required": ["links", "watch"], "properties": {"links": {"type": "array", "items": LINK},
                                                               "watch": {"type": "array", "items": {"type": "string"}}}}}
ASK_SCHEMA = {"name": "reply", "strict": True, "schema": {"type": "object", "additionalProperties": False,
              "required": ["answer", "citations"], "properties": {
                  "answer": {"type": "string"},
                  "citations": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["ad", "quote"],
                                                           "properties": {"ad": {"type": "string"}, "quote": {"type": "string"}}}}}}}


def history(date, fleet="737"):
    docs = [d for d in FLEETS[fleet] if d["date"] <= date]
    return docs, "\n\n".join(f"[AD {d['ad']} | {d['date']} | {'engine AD: ' + ', '.join(d['engines']) if d.get('kind') == 'engine' else 'airframe AD'}]\n{d['text']}"
                               for d in docs)


def messages(run, question):
    # identical prefix for every question about the same date, so follow-ups are served from the cache
    _, text = history(run["date"], fleet_of(run))
    maker = "Airbus" if fleet_of(run) == "A320" else "Boeing"
    aircraft = (f"{maker} {run['model']} series, engines: {run.get('engine') or ENGINES[run['model']]}. Date: {run['date']}."
                + (f" Details: {run['details']}" if run.get("details") else ""))
    return [{"role": "system", "content": SYSTEM.replace("FLEET", SYSTEMS[fleet_of(run)])},
            {"role": "user", "content": f"DIRECTIVES\n\n{text}\n\nEND OF DIRECTIVES\n\nAIRCRAFT: {aircraft}\n\n{question}"}]

# ---------------------------------------------------------------- checks code can prove


def quote_found(ad, quote):
    q = norm(quote)
    return ad in BY_AD and len(q.split()) >= 4 and q in norm(BY_AD[ad]["text"])


def subject(d):
    """What the directive requires, in a line, from its own summary. Where that is boilerplate, what prompted it."""
    for m in re.finditer(r"\b(?:requires?|requiring) (.{20,200}?)(?:\. |; |, and (?:repair|replacement|corrective)|$)", d["text"]):
        if not m.group(1).startswith(("using", "that ", "actions to correct the unsafe", "actions that are intended")) and "``" not in m.group(1):
            return "Requires " + m.group(1)
    m = re.search(r"\bprompted by (.{20,200}?)(?:\. |; |$)", d["text"])
    return "Prompted by " + m.group(1) if m else d["title"]


def stated(date, fleet="737"):
    """Links the FAA states outright, among directives issued by the date."""
    out = {}
    for d in FLEETS[fleet]:
        if d["date"] > date:
            continue
        for k, refs in (("replaced", d["stated_replaces"]), ("affected", d["stated_affects"])):
            for o in refs:
                if o in BY_AD and BY_AD[o]["date"] < d["date"]:
                    out[(d["ad"], o)] = k
    return out


def verify(run, ans):
    st = stated(run["date"], fleet_of(run))
    gone = {o for (n, o), k in st.items() if k == "replaced"}
    items = []
    for it in ans["in_force"]:
        ad = it["ad"].replace("AD ", "").strip()
        d = BY_AD.get(ad)
        flags = []
        if not d:
            flags.append("not a known AD")
        elif d["date"] > run["date"]:
            flags.append("issued after the date")
        if ad in gone:
            flags.append("FAA states a later AD replaced it")
        items.append({**it, "ad": ad, "date": d and d["date"], "title": d and subject(d), "url": d and d["url"],
                      "quote_ok": quote_found(ad, it["quote"]), "flags": flags})
    links = []
    for l in ans["links"]:
        n, o = l["newer"].replace("AD ", "").strip(), l["older"].replace("AD ", "").strip()
        if n in BY_AD and o in BY_AD and BY_AD[n]["date"] < BY_AD[o]["date"]:
            n, o = o, n                                                   # the date decides which is newer
        links.append({**l, "newer": n, "older": o, "quote_ok": quote_found(n, l["quote"]),
                      "source": "stated by FAA" if (n, o) in st else "found by Savant",
                      "valid": n in BY_AD and o in BY_AD})
    # what the FAA states is certain, so code applies it rather than trusting the model to repeat it
    found = {(l["newer"], l["older"]) for l in links}
    listed = {i["ad"] for i in items}
    for (n, o), k in sorted(st.items()):
        if (n, o) not in found and (n in listed or o in listed):
            links.append({"newer": n, "older": o, "kind": k, "quote": "", "reason": "The FAA states this in the newer directive.",
                          "quote_ok": True, "source": "stated by FAA, added by code", "valid": True})
    removed = [i for i in items if "FAA states a later AD replaced it" in i["flags"]]
    replaced_by = {o: n for (n, o), k in st.items() if k == "replaced"}
    for i in removed:
        i["replaced_by"] = replaced_by.get(i["ad"])
    items = [i for i in items if i not in removed]
    return {"in_force": items, "links": links, "watch": ans["watch"], "removed_by_code": removed}

# ---------------------------------------------------------------- jobs

JOBS, LOCK, CUR = {}, threading.Lock(), threading.local()
JOBS_FILE = ROOT / "jobs.json"
PARALLEL = 3                           # cached runs at once: stays inside the 5M tokens a minute limit


def persist():
    with LOCK:
        keep = dict(sorted(JOBS.items(), key=lambda kv: kv[1]["started"])[-40:])
        JOBS_FILE.write_text(json.dumps(keep), encoding="utf8")


def load_jobs():
    """Jobs survive a restart. One that was running when the server stopped cannot be resumed, so it says so."""
    if JOBS_FILE.exists():
        for jid, j in json.loads(JOBS_FILE.read_text(encoding="utf8")).items():
            if j["state"] == "running":
                j.update(state="error", error="The server restarted while this was running, so it stopped. Answers that had "
                         "arrived are saved. Run the same check again and it picks up from there.")
            JOBS[jid] = j


def stage(text, **kw):
    """What the page shows while a job runs."""
    j = JOBS.get(getattr(CUR, "jid", None))
    if j is not None:
        j.update(stage=text, **kw)


def friendly(e):
    if isinstance(e, urllib.error.HTTPError):
        return {401: "The SubQ API key was refused. Check SUBQ_API_KEY.", 402: "The SubQ account is out of credit.",
                429: "Savant is busy (rate limit) and stayed busy after several retries. Try again in a few minutes."}.get(
                    e.code, f"The SubQ API returned an error ({e.code}). Try again in a minute.")
    if isinstance(e, (TimeoutError, urllib.error.URLError)) or "timed out" in str(e):
        return "Savant did not answer within 15 minutes. The API is slow right now; try again shortly."
    return str(e)[:400]


def start(fn, *args):
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"state": "running", "started": time.time(), "stage": "Starting"}
    persist()

    def go():
        CUR.jid = jid
        try:
            JOBS[jid].update(state="done", result=fn(*args))
        except Exception as e:                                           # shown to the user, not swallowed
            JOBS[jid].update(state="error", error=friendly(e))
        persist()
    threading.Thread(target=go, daemon=True).start()
    return jid


def save(run):
    (RUNS / f"{run['id']}.json").write_text(json.dumps(run, indent=1), encoding="utf8")


def key():
    k = os.environ.get("SUBQ_API_KEY")
    if not k:
        raise RuntimeError("SUBQ_API_KEY is not set, so only saved runs can be opened.")
    return k


def ask_once(run, prompt, schema, label, max_tokens=64000, patient=True):
    """One Savant answer. Rate limits and server errors wait and retry; a cut-off answer is retried once, then dropped.
    A timeout or lost connection is retried once too, unless the caller can do without the answer (patient=False)."""
    base, k, bad = os.environ.get("SUBQ_BASE_URL", "https://api.subq.ai/v1"), key(), 0
    lost = 0
    for attempt in range(8):
        try:
            return call(base, k, messages(run, prompt), "high", f"in-force-app-{run['date']}", schema, max_tokens)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise
            wait = 60 if e.code == 429 else 15
            stage(f"Savant is busy ({'rate limit' if e.code == 429 else f'server error {e.code}'}); retrying {label} in {wait}s")
            time.sleep(wait)
        except (OSError, http.client.HTTPException):
            lost += 1
            if lost == 2 or not patient:
                raise
            stage(f"{label}: the connection timed out; asking again")
        except RuntimeError as e:
            bad += 1
            if bad == 2:
                print(f"{label} dropped: {e}", flush=True)
                return None
            stage(f"{label}: the answer was cut off; asking again")


def journal(run, parts):
    """Where this exact set of requests keeps its answers as they arrive. Any change to the text asked gives a new file."""
    h = hashlib.sha256()
    for name, (prompt, schema) in parts.items():
        h.update(json.dumps([name, schema, hashlib.sha256(json.dumps(messages(run, prompt)).encode()).hexdigest()]).encode())
    folder = RUNS / "partial"
    folder.mkdir(exist_ok=True)
    return folder / f"{h.hexdigest()[:16]}.jsonl"


def read_journal(path):
    """Answers already paid for, and the seconds already spent. A half-written last line is skipped."""
    out, spent = {}, 0
    for line in path.read_text(encoding="utf8").splitlines() if path.exists() else []:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        out[(e["part"], e["i"])] = (e["answer"], e["usage"])
        spent = max(spent, e["t"])
    return out, spent


def runs(run, parts):
    """Each part is asked RUNS_PER_ANSWER times over the same cached history.
    The first request reads the history and fills the cache; the rest run from the cache, PARALLEL at a time.
    Every answer is written to disk as it arrives, so running a failed check again only asks for what is missing."""
    book = journal(run, parts)
    out, spent = read_journal(book)
    t0 = time.time() - spent

    def note(job, res):
        if res:
            with LOCK, book.open("a", encoding="utf8") as f:
                f.write(json.dumps({"part": job[0], "i": job[1], "t": round(time.time() - t0), "answer": res[0], "usage": res[1]}) + "\n")
        return res
    jobs = [(name, i) for i in range(RUNS_PER_ANSWER) for name in parts]
    docs = history(run["date"], fleet_of(run))[0]
    size = sum(len(d["text"]) for d in docs) / 4e6
    todo = [j for j in jobs if j not in out]
    done = [len(jobs) - len(todo)]
    if todo:
        stage(f"Reading all {len(docs)} directives (about {size:.1f}M tokens) in one request: request {done[0] + 1} of {len(jobs)}",
              done=done[0], total=len(jobs))
        first = todo[0]
        out[first] = note(first, ask_once(run, *parts[first[0]], f"request {jobs.index(first) + 1}"))
        done[0] += 1

    jid = getattr(CUR, "jid", None)

    def one(job):
        CUR.jid = jid                       # worker threads report progress to the same job
        res = note(job, ask_once(run, *parts[job[0]], f"request {jobs.index(job) + 1}"))
        with LOCK:
            done[0] += 1
            stage(f"Answering from the cache: {done[0]} of {len(jobs)} requests done", done=done[0], total=len(jobs))
        return job, res
    stage(f"History cached. Answering from the cache: {done[0]} of {len(jobs)} requests done", done=done[0], total=len(jobs))
    with ThreadPool(PARALLEL) as ex:
        out.update(dict(ex.map(one, todo[1:])))
    size = lambda res: len(next(iter(res[0].values()))) if res else 0
    for name in parts:                      # a near-empty run (a known failure mode) is asked again once, from the cache
        biggest = max(size(out.get((name, i))) for i in range(RUNS_PER_ANSWER))
        for i in range(RUNS_PER_ANSWER):
            if biggest >= 10 and size(out.get((name, i))) < 0.5 * biggest:
                stage(f"One answer came back nearly empty; asking again from the cache")
                try:
                    again = ask_once(run, *parts[name], f"request {name} {i + 1} again", patient=False)
                except (OSError, http.client.HTTPException) as e:      # a second opinion is optional: keep the answer we have
                    print(f"{name} {i + 1} kept as it was: {e}", flush=True)
                    continue
                if size(again) > size(out.get((name, i))):
                    out[(name, i)] = note((name, i), again)
    got = {name: [out[(name, i)][0] for i in range(RUNS_PER_ANSWER) if out.get((name, i))] for name in parts}
    keep = RUNS.parent / "answers"                 # raw answers are on disk before any processing, so a later crash loses nothing
    keep.mkdir(exist_ok=True)
    (keep / f"{run['id']}_{uuid.uuid4().hex[:4]}.json").write_text(json.dumps({"run": run, "parts": list(parts), "got": got,
                                                                             "usage": [v[1] for v in out.values() if v]}), encoding="utf8")
    book.unlink(missing_ok=True)                   # complete and saved above; asking again later is a fresh check
    if not any(got.values()) or any(not a for n, a in got.items() if n in ("links", "sheet")):
        raise RuntimeError("Savant did not return a complete answer. Please try again.")
    use = [v[1] for v in out.values() if v]
    stage("Checking quotes and dates")
    return got, {"runs": min(len(a) for a in got.values()), "requests": len(use), "seconds": round(time.time() - t0),
                 "usd": round(sum(cost(u) for u in use), 4), "tokens": max(u.get("prompt_tokens", 0) for u in use),
                 "cached": [(u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) for u in use]}


def tier_of(votes, n):
    if n == 1:
        return "single"
    return "trust" if votes == n else "doubt" if votes == 1 and n >= 3 else "check"


def vote(lists, key_of):
    """Keep one copy of each item, preferring one whose quote was found, and count the runs that listed it."""
    seen, votes = {}, collections.Counter()
    for items in lists:
        mine = {}
        for it in items:
            mine.setdefault(key_of(it), it)
        for k, it in mine.items():
            votes[k] += 1
            if k not in seen or (it.get("quote_ok") and not seen[k].get("quote_ok")):
                seen[k] = it
    out = []
    for k, it in seen.items():
        certain = it.get("source", "").startswith("stated")
        out.append({**it, "votes": votes[k], "tier": "certain" if certain else tier_of(votes[k], len(lists))})
    order = {"certain": 0, "trust": 1, "single": 2, "check": 2, "doubt": 3}
    return sorted(out, key=lambda x: (order[x["tier"]], x.get("ad") or x.get("newer") or ""))


def do_report(model, date, details, engine=None):
    run = {"id": f"{model}_{date}_{uuid.uuid4().hex[:4]}", "model": model, "date": date, "details": details.strip(),
           "engine": engine or ENGINES[model], "questions": [], "audits": []}
    docs, _ = history(date, fleet_of(run))
    sc = scopes(run)
    parts = {name: (FORCE + "\n\n" + text, FORCE_SCHEMA) for name, text, _ in sc}
    parts["links"] = (LINKS, LINKS_SCHEMA)
    got, meta = runs(run, parts)
    force, voted = [], []
    for name, _, mine in sc:
        reps = [verify(run, {"in_force": a["in_force"], "links": [], "watch": []}) for a in got[name]]
        force += reps
        if reps:
            voted.append([i for i in vote([x["in_force"] for x in reps], lambda i: i["ad"]) if mine(i["ad"]) or i["ad"] not in BY_AD])
    listed = [{"ad": i["ad"], "why": "", "quote": ""} for x in force for i in x["in_force"]]
    links = [verify(run, {"in_force": listed, "links": a["links"], "watch": a["watch"]}) for a in got["links"]]
    report = {"in_force": merge(voted, lambda i: i["ad"]),
              "links": vote([x["links"] for x in links], lambda l: (l["newer"], l["older"])),
              "watch": got["links"][0]["watch"],
              "removed_by_code": list({i["ad"]: i for x in force for i in x["removed_by_code"]}.values())}
    run.update(raw=got, report=report, docs=len(docs), **meta)
    save(run)
    return run


REVISIONS = collections.defaultdict(list)
for _ad in BY_AD:
    REVISIONS[re.sub(r"R\d$", "", _ad)].append(_ad)


def parse_sheet(text):
    """AD numbers from any text: "AD 2019-03-26", "2019-03-26 R1", "19-03-26". A number given without its revision
    becomes the latest revision held."""
    out = set()
    for m in build.REF.findall(text):
        ad = build.canon(m)
        if ad not in BY_AD and REVISIONS.get(ad):
            ad = sorted(REVISIONS[ad])[-1]
        out.add(ad)
    return sorted(out)


def xlsx_text(data):
    """The cells of every sheet in an Excel file, as tab-separated text. Standard library only.
    Cells Excel turned into dates (2019-03-26 typed as an AD number becomes a date) are turned back into yyyy-mm-dd."""
    import datetime, io, zipfile
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    shared = []
    if "xl/sharedStrings.xml" in names:
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            shared.append("".join(x.text or "" for x in si.iter("{%s}t" % ns["m"])))
    date_styles = set()
    if "xl/styles.xml" in names:
        st = ET.fromstring(z.read("xl/styles.xml"))
        custom = {int(f.get("numFmtId")): f.get("formatCode", "") for f in st.findall("m:numFmts/m:numFmt", ns)}
        xfs = st.find("m:cellXfs", ns)
        for i, xf in enumerate(xfs.findall("m:xf", ns) if xfs is not None else []):
            fid = int(xf.get("numFmtId", 0))
            code = re.sub(r'"[^"]*"|\[[^]]*\]', "", custom.get(fid, "")).lower()
            if 14 <= fid <= 22 or 45 <= fid <= 47 or ("y" in code and "d" in code):
                date_styles.add(i)
    rows = []
    for n in sorted(x for x in names if re.match(r"xl/worksheets/sheet\d+\.xml$", x)):
        for row in ET.fromstring(z.read(n)).iter("{%s}row" % ns["m"]):
            cells = []
            for c in row.findall("m:c", ns):
                v, kind = c.find("m:v", ns), c.get("t")
                if kind == "s" and v is not None:
                    cells.append(shared[int(v.text)])
                elif kind == "inlineStr":
                    cells.append("".join(x.text or "" for x in c.iter("{%s}t" % ns["m"])))
                elif v is not None and int(c.get("s", 0)) in date_styles:
                    cells.append((datetime.date(1899, 12, 30) + datetime.timedelta(days=float(v.text))).isoformat())
                elif v is not None:
                    cells.append(v.text)
            rows.append("\t".join(cells))
    return "\n".join(rows)


def code_findings(run, ads):
    """Problems code can prove from the FAA's own statements and dates, with no model."""
    st, out = stated(run["date"], fleet_of(run)), []
    by_older = {o: n for (n, o), k in st.items() if k == "replaced"}
    for ad in ads:
        d = BY_AD.get(ad)
        if not d:
            out.append({"ad": ad, "issue": "unknown", "reason": f"Not a {'Airbus A320 family' if fleet_of(run) == 'A320' else 'Boeing 737'} AD in the FAA history held here."})
        elif d["date"] > run["date"]:
            out.append({"ad": ad, "issue": "not_yet_issued", "reason": f"Issued {d['date']}, after the date."})
        elif ad in by_older:
            out.append({"ad": ad, "issue": "superseded", "replaced_by": by_older[ad], "quote": "", "quote_ok": True,
                        "source": "stated by FAA", "reason": f"The FAA states AD {by_older[ad]} replaced it."})
    return out


def do_audit(run_id, sheet, planted=None):
    run = json.loads((RUNS / f"{run_id}.json").read_text(encoding="utf8"))
    ads = parse_sheet(sheet)
    if not ads:
        raise RuntimeError("No AD numbers found on the sheet. Use numbers such as 2019-03-26.")
    sheet_text = "\n\nSTATUS SHEET (" + str(len(ads)) + " ADs tracked):\n" + "\n".join(ads)
    sc = scopes(run)
    parts = {f"missing, {name}": (MISSING + "\n" + text.replace("list only", "report only missing") + sheet_text, AUDIT_SCHEMA)
             for name, text, _ in sc}
    parts["sheet"] = (ON_SHEET + sheet_text, AUDIT_SCHEMA)
    got, meta = runs(run, parts)
    on_sheet = set(ads)
    owner = {f"missing, {name}": mine for name, _, mine in sc}

    gone = {o for (n, o), k in stated(run["date"], fleet_of(run)).items() if k == "replaced"}

    def check_all(answers, name):
        lists = []
        for a in answers:
            items = []
            for f in a["findings"]:
                ad = f["ad"].replace("AD ", "").strip()
                flags = [] if ad in BY_AD else ["not a known AD"]
                if f["issue"] == "missing" and ad in on_sheet:
                    flags.append("already on the sheet")
                if f["issue"] == "missing" and ad in gone:
                    flags.append("FAA states a later AD replaced it")
                if f["issue"] != "missing" and ad not in on_sheet:
                    flags.append("not on the sheet")
                items.append({**f, "ad": ad, "flags": flags, "quote_ok": quote_found(ad, f["quote"]), "source": "found by Savant",
                              "title": BY_AD[ad]["title"] if ad in BY_AD else "", "url": BY_AD[ad]["url"] if ad in BY_AD else ""})
            lists.append(items)
        return lists
    code, rejected, voted = code_findings(run, ads), [], []
    for name, answers in got.items():
        lists = check_all(answers, name)
        if name in owner:                                  # a missing-ADs part only speaks for its own slice
            lists = [[f for f in items if f["issue"] == "missing" and (f["ad"] not in BY_AD or owner[name](f["ad"]))] for items in lists]
        else:
            lists = [[f for f in items if f["issue"] != "missing"] for items in lists]
        rejected += [f for items in lists for f in items if f["flags"]]      # code can prove these wrong, so they get no vote
        lists = [[f for f in items if not f["flags"]] for items in lists]
        if lists:
            voted.append(vote(lists, lambda f: (f["ad"], f["issue"])))
    answers = got
    found = merge(voted, lambda f: (f["ad"], f["issue"]))
    have = {(f["ad"], f["issue"]) for f in found}
    for f in code:                                        # certain findings are shown even if no run reported them
        if (f["ad"], f["issue"]) in have:
            for g in found:
                if (g["ad"], g["issue"]) == (f["ad"], f["issue"]):
                    g.update(tier="certain", source="stated by FAA, confirmed by Savant")
        else:
            found.append({**f, "votes": 0, "tier": "certain", "flags": [], "title": BY_AD.get(f["ad"], {}).get("title", ""),
                          "url": BY_AD.get(f["ad"], {}).get("url", "")})
    audit = {"id": uuid.uuid4().hex[:6], "sheet": ads, "findings": found, "raw": answers, "planted": planted, **meta,
             "rejected_by_code": list({(f["ad"], f["issue"]): f for f in rejected}.values())}
    run.setdefault("audits", []).append(audit)
    save(run)
    return audit


def sample_sheet(run_id):
    """A demo sheet with known gaps, built from a saved report: some trusted ADs left off, some replaced ADs and some other-model ADs added."""
    run = json.loads((RUNS / f"{run_id}.json").read_text(encoding="utf8"))
    rnd = random.Random(run_id)
    # the sheet starts from everything the report says may apply (trust or check), as a real operator's list would
    trusted = [i["ad"] for i in run["report"]["in_force"] if i.get("tier", "trust") in ("trust", "certain", "check", "single") and not i["flags"]]
    st = stated(run["date"], fleet_of(run))
    replaced = sorted({o for (n, o), k in st.items() if k == "replaced" and o in BY_AD})
    corpus = FLEETS[fleet_of(run)]
    if fleet_of(run) == "A320":
        other = [d["ad"] for d in corpus if d["date"] <= run["date"] and d.get("kind") == "airframe" and run["model"] not in d["title"]
                 and "all " not in d["text"][:300].lower() and d["ad"] not in replaced]
    else:
        suffix = run["model"].split("-")[1]
        other = [d["ad"] for d in corpus if d["date"] <= run["date"] and "737" in d["title"] and f"-{suffix}" not in d["title"]
                 and "737 Series" not in d["title"] and "all " not in d["text"][:300].lower() and d["ad"] not in replaced]
    fitted = run.get("engine") or ENGINES[run["model"]]
    wrong_engine = [d["ad"] for d in corpus if d["date"] <= run["date"] and d.get("kind") == "engine" and fitted not in d["engines"]
                    and d["ad"] not in replaced]
    on_engine = [a for a in trusted if BY_AD[a].get("kind") == "engine"]
    missing = rnd.sample(on_engine, min(2, len(on_engine)))
    missing += rnd.sample([a for a in trusted if a not in missing], 6 - len(missing))
    sup = rnd.sample(replaced, 4)
    na = rnd.sample(other, 2) + (rnd.sample(wrong_engine, 1) if wrong_engine else rnd.sample(other, 1))
    rows = sorted(set(trusted) - set(missing) | set(sup) | set(na))
    return {"sheet": "\n".join(f"{a}, tracked" for a in rows),
            "planted": {"missing": missing, "superseded": sup, "not_applicable": na}}


def do_ask(run_id, question):
    run = json.loads((RUNS / f"{run_id}.json").read_text(encoding="utf8"))
    t0 = time.time()
    stage("Answering from the cached history")
    res = ask_once(run, "QUESTION: " + question, ASK_SCHEMA, "the answer", 32000)
    if not res:
        raise RuntimeError("Savant did not return a complete answer. Please try again.")
    ans, usage = res
    q = {"question": question, "answer": ans["answer"], "seconds": round(time.time() - t0), "usd": round(cost(usage), 4),
         "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0), "tokens": usage.get("prompt_tokens", 0),
         "citations": [{**c, "ad": c["ad"].replace("AD ", "").strip(), "quote_ok": quote_found(c["ad"].replace("AD ", "").strip(), c["quote"])}
                       for c in ans["citations"]]}
    run["questions"].append(q)
    save(run)
    return q


_BM = {}


def search_window(run, budget=None):
    """What a 128K retrieval system would put in front of the model for this aircraft: the best-ranked directives
    (same BM25 search and budget as the benchmark) for a query naming the model, engines and details.
    With budget (in characters), the same search at another context size."""
    from search import BM25, pack, BUDGET_CHARS
    fl = fleet_of(run)
    if fl not in _BM:
        _BM[fl] = BM25(FLEETS[fl])
    maker = "Airbus" if fl == "A320" else "The Boeing Company"
    q = (f"This AD applies to {maker} Model {run['model']} series airplanes, certificated in any category. "
         f"{run.get('engine') or ENGINES[run['model']]} engines. {run.get('details', '')}")
    return {d["ad"] for d in pack(_BM[fl], {"text": q, "date": run["date"] + "~"}, budget or BUDGET_CHARS)}


ZONES = [   # where on the aircraft a directive acts, from keywords in the FAA summary (code, not the model)
    ("engines", r"engine|nacelle|thrust reverser|pylon|strut|fan blade|turbine|compressor|\bapu\b|auxiliary power"),
    ("landing gear", r"landing gear|wheel|brake|\btire|axle|trunnion"),
    ("tail", r"stabilizer|elevator|rudder|vertical fin|empennage|\btail\b|tail cone"),
    ("wings", r"\bwings?\b|slat|flaps?\b|aileron|spoiler|leading edge|trailing edge"),
    ("doors", r"\bdoors?\b"),
    ("flight deck", r"flight deck|cockpit|windshield|\bwindows?\b|display|autopilot|flight control computer|flight management|instrument"),
    ("fuel", r"\bfuel"),
    ("cabin", r"oxygen|lavator|\bseats?\b|galley|cabin|passenger|escape slide|evacuation|smoke"),
    ("fuselage", r"fuselage|\bskin|lap joint|\bframes?\b|stringer|bulkhead|keel beam|body"),
    ("electrical", r"wiring|electric|battery|generator"),
    ("hydraulics", r"hydraulic")]


def zone(d):
    """The zone whose keyword comes first after 'requires' in the summary; engine directives are engines."""
    if d.get("kind") == "engine":
        return "engines"
    s = d["text"].split(" RULE: ")[0].lower()
    m = re.search(r"requires?|prompted by", s)
    s = s[m.start():] if m else s
    hits = [(m.start(), z) for z, p in ZONES if (m := re.search(p, s))]
    return min(hits)[1] if hits else "other systems"


ZONE_OF = {d["ad"]: zone(d) for d in BY_AD.values()}
DIAL = [32_000, 64_000, 128_000, 256_000, 512_000, 1_000_000]   # context sizes, in tokens, for the context dial


def cap_trust(items):
    """Three runs can agree on the same mistake. If code can't find the quote in the FAA text, the label is check, not trust."""
    for i in items:
        if i.get("tier") == "trust" and not i.get("quote_ok"):
            i["tier"] = "check"
    items.sort(key=lambda i: {"certain": 0, "trust": 1, "doubt": 3}.get(i.get("tier"), 2))


def annotate(run):
    """Mark every item whose evidence a 128K search would not have shown, so the page can say so item by item."""
    for items in [(run.get("report") or {}).get(k, []) for k in ("in_force", "links")] + [a["findings"] for a in run.get("audits", [])]:
        cap_trust(items)
    seen = search_window(run)
    hidden = lambda ads: [a for a in ads if a and a in BY_AD and a not in seen]
    rep, counts = run.get("report") or {}, collections.Counter()
    for i in rep.get("in_force", []):
        i["hidden_from_search"] = hidden([i["ad"]])
        counts["in_force"] += 1; counts["in_force_hidden"] += bool(i["hidden_from_search"])
    for l in rep.get("links", []):
        l["hidden_from_search"] = hidden([l["newer"], l["older"]])
        counts["links"] += 1; counts["links_hidden"] += bool(l["hidden_from_search"])
    for a in run.get("audits", []):
        for f in a["findings"]:
            f["hidden_from_search"] = hidden([f["ad"], f.get("replaced_by")])
            counts["findings"] += 1; counts["findings_hidden"] += bool(f["hidden_from_search"])
    ads = {x for l in rep.get("links", []) for x in (l["newer"], l["older"])} | {i["ad"] for i in rep.get("in_force", [])}
    run["ad_dates"] = {x: BY_AD[x]["date"] for x in ads if x in BY_AD}
    docs = history(run["date"], fleet_of(run))[0]
    run["search"] = {"window": len(seen), "held": len(docs), **counts}
    # every directive in the request, in prompt order: [ad, date, kind, zone, start token, tokens, in the 128K search]
    pos, run["timeline"] = 0, []
    for d in docs:
        n = round((len(d["text"]) + 40) / 4)
        run["timeline"].append([d["ad"], d["date"], d.get("kind", "airframe")[0], ZONE_OF[d["ad"]], pos, n, int(d["ad"] in seen)])
        pos += n
    if run.get("tokens"):                  # scale to the prompt size SubQ measured
        k = run["tokens"] / pos
        for x in run["timeline"]:
            x[4], x[5] = round(x[4] * k), round(x[5] * k)
        pos = run["tokens"]
    # the context dial: how many answers each context size could have supported (both ends shown, for a link)
    answers = [[i["ad"]] for i in rep.get("in_force", [])] + [[l["newer"], l["older"]] for l in rep.get("links", [])]
    run["dial"] = []
    from search import BUDGET_CHARS
    for tokens in [t for t in DIAL if t < pos]:
        win = seen if tokens == 128_000 else search_window(run, int(tokens / 128_000 * BUDGET_CHARS))
        run["dial"].append({"tokens": tokens, "directives": len(win & {d["ad"] for d in docs}),
                            "idx": [i for i, d in enumerate(docs) if d["ad"] in win],
                            "answers": sum(all(a in win or a not in BY_AD for a in ads) for ads in answers)})
    run["dial"].append({"tokens": pos, "directives": len(docs), "answers": len(answers), "whole": True})
    return run


def diff_runs(old, new):
    """What changed for one aircraft between two saved checks: directives that became in force, ones that stopped
    (and why, when the FAA text says so), and new links. Pure comparison of two saved reports, no model call."""
    if (old["model"], old.get("engine")) != (new["model"], new.get("engine")):
        raise ValueError("The two checks are for different aircraft or engines")
    if old["date"] >= new["date"]:
        raise ValueError("Pick the earlier check first")
    a = {i["ad"]: i for i in old["report"]["in_force"]}
    b = {i["ad"]: i for i in new["report"]["in_force"]}
    link_key = lambda l: (l["newer"], l["older"])
    olds = {link_key(l) for l in old["report"]["links"]}
    stopped = []
    for ad in a.keys() - b.keys():
        by = [l["newer"] for l in new["report"]["links"] if l["older"] == ad]
        stopped.append({**a[ad], "replaced_by": by[0] if by else None})
    return {"from": old["date"], "to": new["date"], "model": new["model"],
            "became_in_force": sorted((b[x] for x in b.keys() - a.keys()), key=lambda i: i.get("date", "")),
            "no_longer_in_force": sorted(stopped, key=lambda i: i.get("date", "")),
            "new_links": [l for l in new["report"]["links"] if link_key(l) not in olds],
            "unchanged": len(a.keys() & b.keys())}


FEATURED = {   # the saved runs a first-time visitor should open, in order
    "demo-737-300-2006-06-18-replay": ("Southwest replay: the day the missed inspections began",
        "737-300 on 18 Jun 2006. Would the 2004 fuselage-crack directive have shown up? Yes, and a 128K search would have missed it."),
    "demo-737-800-cfm56-7b-v2": ("Today's fleet: a 737-800 with a status-sheet audit",
        "737-800 with CFM56-7B engines on 24 Nov 2026. Full report, plus an audit of a 174-row sheet with 13 planted gaps."),
    "demo-a320-2026-12-18": ("A second fleet: an A320 this month",
        "A320-214 with CFM56-5 engines on 18 Dec 2026. Would the emergency flight-computer directive show up? Yes, in all three runs, and a 128K search would have missed it."),
}


SLUGS = {"demo-737-300-2006-06-18-replay": "southwest", "demo-737-800-cfm56-7b-v2": "audit", "demo-a320-2026-12-18": "a320"}
# every page of the app has its own address; app/index.html reads it to know what to open
PAGES = ["app", "why", "mywork", *SLUGS.values()]


def run_card(r):
    """What the run list shows: a plain title, so saved runs are never six copies of the same line."""
    title, blurb = FEATURED.get(r["id"], (f"{r['model']} on {r['date']}", ""))
    eng = r.get("engine") or ""
    return {"id": r["id"], "slug": SLUGS.get(r["id"], ""), "model": r["model"], "date": r["date"], "details": r.get("details", ""), "engine": eng,
            "title": title, "blurb": blurb or " · ".join(x for x in (eng, r.get("details")) if x),
            "featured": r["id"] in FEATURED, "order": list(FEATURED).index(r["id"]) if r["id"] in FEATURED else 99,
            "requests": r.get("requests"), "audited": bool(r.get("audits"))}


def proof():
    p = ROOT.parent / "data" / "proof.json"
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else {}


def bench():
    """The contest test, summarised for the page: same model, same hidden-link text, 5 aircraft x 3 runs."""
    p = ROOT.parent / "data" / "bench_summary.json"
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else {}

# ---------------------------------------------------------------- web


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, code=200, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = self.path.split("?")[0]
        land = ROOT.parent / "landing" / "dist"
        # the landing page reads the same files as the hosted demo; serve them from the live data
        if p == "/data/info.json":
            p = "/api/info"
        elif m := re.fullmatch(r"/data/run-([\w.-]+)\.json", p):
            p = "/api/run/" + m.group(1)
        if p in ("/", "/index.html"):
            page = land / "index.html" if (land / "index.html").exists() else ROOT / "index.html"
            return self.send(page.read_bytes(), ctype="text/html; charset=utf-8")
        if p.startswith("/assets/") and (land / p[1:]).is_file() and ".." not in p:
            kind = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png"}.get(Path(p).suffix, "application/octet-stream")
            return self.send((land / p[1:]).read_bytes(), ctype=kind)
        if p[1:] in PAGES or p == "/app.html":          # /app.html: links shared before the address was shortened
            return self.send((ROOT / "index.html").read_bytes(), ctype="text/html; charset=utf-8")
        if re.fullmatch(r"/inforce-[a-z-]+\.png", p) and (ROOT.parent / "logos" / p[1:]).exists():
            return self.send((ROOT.parent / "logos" / p[1:]).read_bytes(), ctype="image/png")
        if p == "/api/info":
            runs = sorted((json.loads(f.read_text(encoding="utf8")) for f in RUNS.glob("*.json")), key=lambda r: r["date"])
            return self.send({"models": MODELS, "engines": ENGINES, "fleet_engines": {f: FLEET_ENGINES[f] for f in FLEETS},
                              "fleets": {f: {"count": len(c), "first": c[0]["date"], "last": c[-1]["date"]} for f, c in FLEETS.items()},
                              "first": CORPUS[0]["date"], "last": CORPUS[-1]["date"], "count": len(CORPUS),
                              "live": bool(os.environ.get("SUBQ_API_KEY")), "bench": bench(), "proof": proof(),
                              "runs": sorted((run_card(r) for r in runs), key=lambda c: (c["order"], c["date"]))})
        if p.startswith("/api/run/"):
            f = RUNS / (Path(p).name + ".json")
            return self.send(annotate(json.loads(f.read_text(encoding="utf8")))) if f.exists() else self.send({"error": "no such run"}, 404)
        if p == "/api/diff":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                load = lambda k: json.loads((RUNS / (Path(q[k][0]).name + ".json")).read_text(encoding="utf8"))
                return self.send(diff_runs(load("a"), load("b")))
            except (KeyError, OSError, ValueError) as e:
                return self.send({"error": str(e) if isinstance(e, ValueError) else "Pick two saved checks"}, 400)
        if p.startswith("/api/sample/"):
            f = RUNS / (Path(p).name + ".json")
            return self.send(sample_sheet(Path(p).name)) if f.exists() else self.send({"error": "no such run"}, 404)
        if p.startswith("/api/job/"):
            j = JOBS.get(Path(p).name)
            return self.send({**j, "elapsed": round(time.time() - j["started"])} if j else {"error": "no such job"}, 200 if j else 404)
        self.send({"error": "not found"}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path in ("/api/report", "/api/audit", "/api/ask") and not os.environ.get("SUBQ_API_KEY"):
            return self.send({"error": "No SubQ key is set on this computer, so only saved checks can be opened."}, 400)
        if self.path == "/api/report":
            if body.get("model") not in MODELS or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", body.get("date", "")):
                return self.send({"error": "choose an aircraft model and a date"}, 400)
            engine = body.get("engine") or ENGINES[body["model"]]
            if engine not in FLEET_ENGINES[fleet_of(body)]:
                return self.send({"error": "choose an engine family"}, 400)
            return self.send({"job": start(do_report, body["model"], body["date"], body.get("details", "")[:500], engine)})
        if self.path == "/api/audit":
            if body.get("xlsx"):
                try:
                    body["sheet"] = xlsx_text(base64.b64decode(body["xlsx"])[:20_000_000])
                except Exception:
                    return self.send({"error": "That file could not be read as an Excel workbook (.xlsx). Save it as .xlsx or CSV."}, 400)
            if not (RUNS / f"{body.get('run', '')}.json").exists() or not body.get("sheet", "").strip():
                return self.send({"error": "open a run and paste a status sheet"}, 400)
            if not parse_sheet(body["sheet"]):
                return self.send({"error": "No AD numbers were found on the sheet. AD numbers look like 2019-03-26."}, 400)
            return self.send({"job": start(do_audit, body["run"], body["sheet"][:200_000], body.get("planted"))})
        if self.path == "/api/ask":
            if not (RUNS / f"{body.get('run', '')}.json").exists() or not body.get("question", "").strip():
                return self.send({"error": "open a run and type a question"}, 400)
            return self.send({"job": start(do_ask, body["run"], body["question"].strip()[:1000])})
        self.send({"error": "not found"}, 404)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8737))
    load_jobs()
    print("InForce:", ", ".join(f"{f}: {len(c)} directives" for f, c in FLEETS.items()), f"| open http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
