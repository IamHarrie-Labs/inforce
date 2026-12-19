"""Build the zero-install demo in site/: the same page, reading saved runs from JSON files. No key, no server.

  python build_static.py        then open site/index.html through any static host (GitHub Pages serves site/)
"""
import json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402
import build_review  # noqa: E402

OUT = ROOT / "site"
shutil.rmtree(OUT, ignore_errors=True)
(OUT / "data").mkdir(parents=True)
runs = [json.loads(f.read_text(encoding="utf8")) for f in sorted(server.RUNS.glob("demo-*.json")) if f.stem in server.FEATURED]
for r in runs:
    server.annotate(r)
    r.pop("raw", None)
    for a in r.get("audits", []):
        a.pop("raw", None)
    (OUT / "data" / f"run-{r['id']}.json").write_text(json.dumps(r), encoding="utf8")
    (OUT / "data" / f"sample-{r['id']}.json").write_text(json.dumps(server.sample_sheet(r["id"])), encoding="utf8")
info = {"models": server.MODELS, "fleet_engines": {f: server.FLEET_ENGINES[f] for f in server.FLEETS},
        "fleets": {f: {"count": len(c), "first": c[0]["date"], "last": c[-1]["date"]} for f, c in server.FLEETS.items()},
        "first": server.CORPUS[0]["date"], "last": server.CORPUS[-1]["date"], "count": len(server.CORPUS),
        "live": False, "bench": server.bench(), "proof": server.proof(),
        "runs": sorted((server.run_card(r) for r in runs), key=lambda c: c["order"])}
(OUT / "data" / "info.json").write_text(json.dumps(info), encoding="utf8")
html = (ROOT / "app" / "index.html").read_text(encoding="utf8")
html = html.replace("<script>", "<script>window.IN_FORCE_STATIC=true;</script>\n<script>", 1)
(OUT / "app.html").write_text(html, encoding="utf8")
# front page: the React landing page (landing/, built with `npm run build`), then the logo files both pages use
dist = ROOT / "landing" / "dist"
if not (dist / "index.html").exists():
    sys.exit("Build the landing page first: cd landing && npm install && npm run build")
shutil.copytree(dist, OUT, dirs_exist_ok=True)
for f in (ROOT / "logos").glob("inforce-*.png"):
    shutil.copy(f, OUT / f.name)
(OUT / ".nojekyll").write_text("", encoding="utf8")
(OUT / "review.html").write_text(build_review.page(), encoding="utf8")       # the page a reviewer marks findings on
# every page has its own name, all served by the one app file. Old links (/app.html?run=..) still open the right page
(OUT / "vercel.json").write_text(json.dumps({"cleanUrls": True, "trailingSlash": False,
    "rewrites": [{"source": f"/{p}", "destination": "/app"} for p in server.PAGES if p != "app"],
    "headers": [{"source": "/review", "headers": [{"key": "X-Robots-Tag", "value": "noindex"}]}]}, indent=1), encoding="utf8")
print(f"site/ built: {len(runs)} saved runs, {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) // 1024} KB")
