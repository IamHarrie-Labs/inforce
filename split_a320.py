"""Ask the newest part of the A320 history in smaller date ranges, after one question for 2017 to 2026 came back short.
Answers are saved as they arrive (app/runs/partial) and in full in app/answers; run it again to resume."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402

RUN = {"id": "A320_2026-12-18_newest", "model": "A320", "engine": "CFM56-5", "date": "2026-12-18", "details": "Model A320-214"}


def parts():
    return {n: (server.FORCE + "\n\n" + t, server.FORCE_SCHEMA) for n, t, _ in server.scopes(RUN)[2:-1]}


if __name__ == "__main__":
    print(list(parts()), flush=True)
    got, meta = server.runs(RUN, parts())
    (ROOT / "data" / "a320_newest.json").write_text(json.dumps({"got": got, "meta": meta}), encoding="utf8")
    print({k: [len(a["in_force"]) for a in v] for k, v in got.items()}, meta["usd"])
