"""The app's request handling, with a fake Savant: retries, dropped answers, voting, audits, Excel sheets, restarts.

  python -m unittest discover tests
"""
import io, json, os, sys, tempfile, threading, unittest, urllib.error, zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "app")]
import server  # noqa: E402

DATE = "2026-11-24"
ST = server.stated(DATE)
NEW, OLD = next((n, o) for (n, o), k in ST.items() if k == "replaced")
HELD = [d["ad"] for d in server.CORPUS if d["date"] <= DATE and d["ad"] not in {o for (n, o) in ST}]
USAGE = {"prompt_tokens": 1_100_000, "completion_tokens": 2000, "prompt_tokens_details": {"cached_tokens": 1_099_000}}


def quote(ad):
    return " ".join(server.BY_AD[ad]["text"].split()[20:30]) if ad in server.BY_AD else "invented quote for a number that does not exist"


class Fake:
    """Stands in for run.call. `script` is a list of things to do on successive calls: "ok", "429", "cut", "slow"."""

    def __init__(self, script=()):
        self.script, self.n, self.lock, self.per = list(script), 0, threading.Lock(), {}

    def __call__(self, base, key, msgs, effort, cache_key, schema, max_tokens):
        with self.lock:
            self.n += 1
            n, what = self.n, (self.script.pop(0) if self.script else "ok")
        if what == "429":
            raise urllib.error.HTTPError("u", 429, "busy", {}, None)
        if what == "cut":
            raise RuntimeError("incomplete answer (finish_reason=length)")
        if what == "slow":
            raise TimeoutError("The read operation timed out")
        name = schema["name"]
        with self.lock:
            slot = (name, msgs[-1]["content"][-400:])          # each narrow question counts its own runs
            k = self.per[slot] = self.per.get(slot, 0) + 1
        if name == "in_force":   # HELD[0] in every run, HELD[1] in two, HELD[2] in one
            items = [HELD[0]] + ([HELD[1]] if k <= 2 else []) + ([HELD[2]] if k == 1 else [])
            items.append("2004-15-12")                         # Savant sometimes names a number that does not exist
            return {"in_force": [{"ad": a, "why": "applies", "quote": quote(a)} for a in items]}, USAGE
        if name == "links":
            return {"links": [{"newer": OLD, "older": NEW, "kind": "replaced", "quote": quote(NEW), "reason": "r"}], "watch": ["check"]}, USAGE
        if name == "audit":
            return {"findings": [{"ad": HELD[3], "issue": "missing", "replaced_by": "", "quote": quote(HELD[3]), "reason": "applies"}]}, USAGE
        return {"answer": "yes", "citations": [{"ad": HELD[0], "quote": quote(HELD[0])}]}, USAGE


class AppTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(server, "RUNS", Path(self.tmp.name)), mock.patch.dict(os.environ, {"SUBQ_API_KEY": "test"}),
                        mock.patch.object(server.time, "sleep", lambda s: None)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def report(self, script=()):
        fake = Fake(script)
        with mock.patch.object(server, "call", fake):
            return server.do_report("737-800", DATE, "line number 2500"), fake

    def test_report_votes_three_runs_of_each_part(self):
        run, fake = self.report()
        self.assertEqual(fake.n, 15)
        tiers = {i["ad"]: i["tier"] for i in run["report"]["in_force"]}
        self.assertEqual((tiers[HELD[0]], tiers[HELD[2]]), ("trust", "doubt"))
        self.assertEqual(tiers[HELD[1]], "check")
        self.assertIn("not a known AD", next(i for i in run["report"]["in_force"] if i["ad"] == "2004-15-12")["flags"])
        self.assertTrue(list((server.RUNS.parent / "answers").glob("*.json")), "raw answers saved before processing")
        link = next(l for l in run["report"]["links"] if (l["newer"], l["older"]) == (NEW, OLD))
        self.assertEqual(link["tier"], "certain", "a stated link is certain and direction comes from the dates")
        self.assertTrue((server.RUNS / f"{run['id']}.json").exists())

    def test_agreement_without_a_found_quote_is_not_trust(self):
        items = [{"tier": "check", "quote_ok": True}, {"tier": "trust", "quote_ok": False}, {"tier": "certain", "quote_ok": False}, {"tier": "trust", "quote_ok": True}]
        server.cap_trust(items)
        self.assertEqual([i["tier"] for i in items], ["certain", "trust", "check", "check"])

    def test_rate_limit_waits_and_retries(self):
        run, fake = self.report(["429", "429"])
        self.assertEqual(fake.n, 17)
        self.assertEqual(run["runs"], 3)

    def test_cut_off_answer_is_retried_then_dropped(self):
        with mock.patch.object(server, "PARALLEL", 1):      # in parallel, the two cut-offs can land on different requests
            run, fake = self.report(["ok", "cut", "cut"])
        self.assertEqual(run["runs"], 2, "one run lost; labels come from the runs that finished")
        self.assertEqual(run["requests"], 14)

    def test_one_timeout_is_retried(self):
        run, fake = self.report(["ok", "slow"])
        self.assertEqual((fake.n, run["runs"], run["requests"]), (16, 3, 15))

    def test_failed_check_resumes_from_saved_answers(self):
        with mock.patch.object(server, "PARALLEL", 1):
            with self.assertRaises(TimeoutError):
                self.report(["ok"] * 5 + ["slow"] * 40)
            run, fake = self.report()
        self.assertEqual(fake.n, 10, "the five answers already paid for are not asked again")
        self.assertEqual((run["runs"], run["requests"]), (3, 15))
        self.assertFalse(list((server.RUNS / "partial").glob("*")), "a finished check leaves nothing behind")
        self.assertEqual(self.report()[1].n, 15, "a later check of the same aircraft is a fresh one")

    def test_timeout_on_optional_re_ask_keeps_the_check(self):
        many = {"in_force": [{"ad": ad, "why": "w", "quote": quote(ad)} for ad in HELD[:12]]}
        fake, calls = Fake(), []

        def call(base, k, msgs, effort, ck, schema, mt):
            calls.append(1)
            if len(calls) == 1:                     # nearly empty, so it is asked again at the end, and that times out
                return {"in_force": []}, USAGE
            if len(calls) == 16:
                raise TimeoutError("The read operation timed out")
            return (many, USAGE) if schema["name"] == "in_force" else fake(base, k, msgs, effort, ck, schema, mt)
        with mock.patch.object(server, "call", call):
            run = server.do_report("737-800", DATE, "")
        self.assertEqual((len(calls), run["requests"]), (16, 15))

    def test_all_cut_off_raises_plain_message(self):
        with self.assertRaisesRegex(RuntimeError, "did not return a complete answer"):
            self.report(["cut"] * 40)

    def test_audit_and_follow_up(self):
        run, _ = self.report()
        sheet = "\n".join(f"AD {a}, complied" for a in [HELD[0], OLD, "2099-01-01"])
        with mock.patch.object(server, "call", Fake()):
            a = server.do_audit(run["id"], sheet)
            q = server.do_ask(run["id"], "Which applies?")
        got = {(f["ad"], f["issue"]): f["tier"] for f in a["findings"]}
        self.assertEqual(got[(HELD[3], "missing")], "trust")
        self.assertEqual(got[(OLD, "superseded")], "certain")
        self.assertEqual(got[("2099-01-01", "unknown")], "certain")
        self.assertTrue(q["citations"][0]["quote_ok"])

    def test_job_runner_shows_stages_and_saves(self):
        with mock.patch.object(server, "JOBS_FILE", Path(self.tmp.name) / "jobs.json"), mock.patch.object(server, "call", Fake()):
            jid = server.start(server.do_report, "737-800", DATE, "")
            for _ in range(200):
                if server.JOBS[jid]["state"] != "running":
                    break
                threading.Event().wait(0.05)
            j = server.JOBS[jid]
            self.assertEqual(j["state"], "done", j.get("error"))
            self.assertEqual((j["done"], j["total"]), (15, 15))
            self.assertIn(jid, json.loads((Path(self.tmp.name) / "jobs.json").read_text(encoding="utf8")))

    def test_every_function_defined_once(self):
        import re as _re
        names = _re.findall(r"^def (\w+)", (ROOT / "app" / "server.py").read_text(encoding="utf8"), _re.M)
        self.assertEqual([n for n in names if names.count(n) > 1], [])

    def test_near_empty_run_is_asked_again(self):
        class Thin(Fake):
            def __call__(self, *a):
                ans, u = super().__call__(*a)
                if a[5]["name"] == "audit":
                    with self.lock:
                        self.audits = getattr(self, "audits", 0) + 1
                    many = [{"ad": h, "issue": "missing", "replaced_by": "", "quote": quote(h), "reason": "r"} for h in HELD[3:15]]
                    ans = {"findings": many[:1] if self.audits == 2 else many}
                return ans, u
        run, _ = self.report()
        fake = Thin()
        with mock.patch.object(server, "call", fake):
            a = server.do_audit(run["id"], f"{HELD[0]}")
        self.assertEqual(fake.audits, 16, "the thin run was asked again")
        self.assertTrue(all(f["tier"] == "trust" for f in a["findings"] if f["ad"] in HELD[3:15]))

    def test_provably_wrong_findings_get_no_vote(self):
        class OnSheet(Fake):
            def __call__(self, *a):
                ans, u = super().__call__(*a)
                if a[5]["name"] == "audit":
                    ans = {"findings": [{"ad": HELD[0], "issue": "missing", "replaced_by": "", "quote": "", "reason": "r"}]}
                return ans, u
        run, _ = self.report()
        with mock.patch.object(server, "call", OnSheet()):
            a = server.do_audit(run["id"], f"{HELD[0]}")
        self.assertNotIn((HELD[0], "missing"), {(f["ad"], f["issue"]) for f in a["findings"]})
        self.assertEqual(a["rejected_by_code"][0]["flags"], ["already on the sheet"])

    def test_missing_but_replaced_is_rejected(self):
        class Replaced(Fake):
            def __call__(self, *a):
                ans, u = super().__call__(*a)
                if a[5]["name"] == "audit":
                    ans = {"findings": [{"ad": OLD, "issue": "missing", "replaced_by": "", "quote": "", "reason": "r"}]}
                return ans, u
        run, _ = self.report()
        with mock.patch.object(server, "call", Replaced()):
            a = server.do_audit(run["id"], f"{HELD[0]}")
        self.assertNotIn((OLD, "missing"), {(f["ad"], f["issue"]) for f in a["findings"]})

    def test_invisible_to_search_marks(self):
        run, _ = self.report()
        out = server.annotate(json.loads((server.RUNS / f"{run['id']}.json").read_text(encoding="utf8")))
        seen = server.search_window(run)
        self.assertLess(len(seen), len(server.history(DATE)[0]) // 3, "128K search sees only a slice")
        for i in out["report"]["in_force"]:
            self.assertEqual(bool(i["hidden_from_search"]), i["ad"] in server.BY_AD and i["ad"] not in seen)
        self.assertEqual(out["search"]["in_force"], len(out["report"]["in_force"]))

    def test_overview_data(self):
        run, _ = self.report()
        out = server.annotate(json.loads((server.RUNS / f"{run['id']}.json").read_text(encoding="utf8")))
        tl, docs = out["timeline"], server.history(DATE)[0]
        self.assertEqual([t[0] for t in tl], [d["ad"] for d in docs], "the timeline is the prompt, in prompt order")
        self.assertTrue(all(a[4] + a[5] <= b[4] + 1 for a, b in zip(tl, tl[1:])), "positions increase")
        self.assertEqual(sum(t[6] for t in tl), out["search"]["window"])
        dial = out["dial"]
        self.assertTrue(dial[-1]["whole"])
        self.assertEqual(dial[-1]["answers"], len(out["report"]["in_force"]) + len(out["report"]["links"]))
        sizes = [d["answers"] for d in dial]
        self.assertEqual(sizes, sorted(sizes), "a bigger window never supports fewer answers")
        self.assertIn(server.zone({"kind": "engine", "text": "x"}), ["engines"])
        self.assertEqual(server.zone({"text": "S RULE: x".replace("S", "This AD requires inspecting the fuselage lap joints")}), "fuselage")

    def test_diff_between_checks(self):
        mk = lambda date, ads, links: {"model": "737-800", "engine": "CFM56-7B", "date": date,
                                      "report": {"in_force": [{"ad": x, "date": "2000-01-01"} for x in ads],
                                                 "links": [{"newer": n, "older": o, "kind": "replaces"} for n, o in links]}}
        d = server.diff_runs(mk("2020-01-01", ["A", "B", "C"], [("B", "A")]), mk("2021-01-01", ["B", "C", "D"], [("B", "A"), ("D", "C")]))
        self.assertEqual([i["ad"] for i in d["became_in_force"]], ["D"])
        self.assertEqual([i["ad"] for i in d["no_longer_in_force"]], ["A"])
        self.assertEqual(d["no_longer_in_force"][0]["replaced_by"], "B")
        self.assertEqual([(l["newer"], l["older"]) for l in d["new_links"]], [("D", "C")])
        self.assertEqual(d["unchanged"], 2)
        with self.assertRaises(ValueError):
            server.diff_runs(mk("2021-01-01", [], []), mk("2020-01-01", [], []))

    def test_demo_runs_named_like_their_files(self):
        real = server.ROOT / "runs"
        for f in real.glob("demo-*.json"):
            self.assertEqual(json.loads(f.read_text(encoding="utf8"))["id"], f.stem, "links like app.html?run=<id> need the id to match the file")
        for k in server.FEATURED:
            self.assertTrue((real / f"{k}.json").exists(), k)

    def test_friendly_errors(self):
        self.assertIn("key was refused", server.friendly(urllib.error.HTTPError("u", 401, "", {}, None)))
        self.assertIn("15 minutes", server.friendly(TimeoutError("timed out")))

    def test_jobs_survive_restart(self):
        with mock.patch.object(server, "JOBS_FILE", Path(self.tmp.name) / "jobs.json"), mock.patch.dict(server.JOBS, clear=True):
            server.JOBS["a"] = {"state": "running", "started": 1.0}
            server.JOBS["b"] = {"state": "done", "started": 2.0, "result": {"x": 1}}
            server.persist()
            server.JOBS.clear()
            server.load_jobs()
            self.assertEqual(server.JOBS["a"]["state"], "error")
            self.assertIn("restarted", server.JOBS["a"]["error"])
            self.assertEqual(server.JOBS["b"]["result"], {"x": 1})


class Sheets(unittest.TestCase):
    def test_messy_numbers(self):
        rev = next(a for a in server.BY_AD if a.endswith("R1"))
        base = rev[:-2]
        text = f"AD{HELD[0]} done\n{base} R1 recurring\n{HELD[1][2:]} (short year)\n{base}"
        got = server.parse_sheet(text)
        self.assertIn(HELD[0], got)
        self.assertIn(rev, got)
        self.assertIn(HELD[1], got)

    def test_excel_with_a_number_turned_into_a_date(self):
        ad = next(a for a in HELD if a.startswith("20") and int(a[5:7]) <= 12)
        import datetime
        serial = (datetime.date(int(ad[:4]), int(ad[5:7]), int(ad[8:10])) - datetime.date(1899, 12, 30)).days
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            m = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
            z.writestr("xl/sharedStrings.xml", f'<sst {m}><si><t>AD {HELD[0]}</t></si></sst>')
            z.writestr("xl/styles.xml", f'<styleSheet {m}><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
            z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {m}><sheetData><row><c t="s"><v>0</v></c></row>'
                       f'<row><c s="1"><v>{serial}</v></c><c><v>35000</v></c></row></sheetData></worksheet>')
        got = server.parse_sheet(server.xlsx_text(buf.getvalue()))
        self.assertEqual(got, sorted([HELD[0], ad]), "flight hours are not mistaken for an AD")


class PageScripts(unittest.TestCase):
    def test_every_script_block_parses(self):
        import re, shutil, subprocess, tempfile
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        html = (Path(__file__).parent.parent / "app" / "index.html").read_text(encoding="utf8")
        for i, block in enumerate(re.findall(r"<script>(.*?)</script>", html, re.S)):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf8") as f:
                f.write(block)
            r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"script block {i}: {r.stderr[:400]}")


if __name__ == "__main__":
    unittest.main()
