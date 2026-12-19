"""Download every FAA airworthiness directive that mentions the Boeing 737 (Federal Register, free, no key)."""
import concurrent.futures as cf, html, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
DOCS = ROOT / "data" / "docs"
API = "https://www.federalregister.gov/api/v1/documents.json?"
FIELDS = ["title", "publication_date", "abstract", "raw_text_url", "html_url", "document_number", "action"]


def get(url, tries=8):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "in-force-research/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if i == tries - 1:
                raise
            if e.code == 429:                 # rate limited: wait as asked, or a minute
                time.sleep(int(e.headers.get("Retry-After") or 0) or 60)
            else:
                time.sleep(2 * 2 ** i)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * 2 ** i)


def listing(term):
    out, page = [], 1
    while True:
        p = [("conditions[term]", term), ("conditions[type][]", "RULE"),
             ("conditions[agencies][]", "federal-aviation-administration"),
             ("per_page", "100"), ("page", page), ("order", "oldest")] + [("fields[]", f) for f in FIELDS]
        d = json.loads(get(API + urllib.parse.urlencode(p)))
        out += d.get("results", [])
        if page >= d.get("total_pages", 1):
            return out
        page += 1


def one(r):
    f = DOCS / (r["document_number"] + ".txt")
    if not f.exists():
        raw = get(r["raw_text_url"])
        if raw is None:
            return 0
        t = html.unescape(re.sub(r"<[^>]+>", " ", raw))
        f.write_text(t, encoding="utf8")
    return f.stat().st_size


if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    rows = {r["document_number"]: r for r in listing('"airworthiness directives" "Model 737"')
            if "irworthiness" in r["title"] and r.get("raw_text_url")}
    with cf.ThreadPoolExecutor(4) as ex:
        sizes = list(ex.map(one, rows.values()))
    missing = [k for k, s in zip(rows, sizes) if s == 0]
    print("no plain text available, skipped:", missing)
    rows = {k: v for k, v in rows.items() if k not in missing}
    sizes = [s for s in sizes if s]
    rows = sorted(rows.values(), key=lambda r: (r["publication_date"], r["document_number"]))
    (ROOT / "data" / "index.json").write_text(json.dumps(rows, indent=1), encoding="utf8")
    print(len(rows), "directives,", rows[0]["publication_date"], "to", rows[-1]["publication_date"],
          "| about", sum(sizes) // 4, "tokens | smallest", min(sizes), "bytes")
