"""Build one self-contained page for a person reviewing InForce's findings: the real app with one saved check inside it.
It opens with a double click, needs no server, no key and no account, and sends nothing anywhere.

  python build_review.py        writes review/InForce-review.html
"""
import base64, json, sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402

RUN = "demo-737-800-cfm56-7b-v2"


def page():
    run = server.annotate(json.loads((server.RUNS / f"{RUN}.json").read_text(encoding="utf8")))
    run.pop("raw", None)
    for a in run.get("audits", []):
        a.pop("raw", None)
    info = {"models": server.MODELS, "fleet_engines": server.FLEET_ENGINES, "first": server.CORPUS[0]["date"],
            "last": server.CORPUS[-1]["date"], "count": len(server.CORPUS), "live": False, "bench": server.bench(),
            "proof": server.proof(), "runs": [server.run_card(run)]}
    data = json.dumps({"/api/info": info, f"/api/run/{RUN}": run, f"/api/sample/{RUN}": server.sample_sheet(RUN)}).replace("</", "<\\/")
    html = (ROOT / "app" / "index.html").read_text(encoding="utf8")
    for f in (ROOT / "logos").glob("inforce-*.png"):
        html = html.replace(f'"{f.name}"', '"data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() + '"')
    return html.replace("<script>", f"<script>window.IN_FORCE_STATIC=true;window.IN_FORCE_REVIEW='{RUN}';window.IN_FORCE_DATA={data};</script>\n<script>", 1)


if __name__ == "__main__":
    out = ROOT / "review" / "InForce-review.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page(), encoding="utf8")
    print(f"{out} ({out.stat().st_size // 1024} KB)")
