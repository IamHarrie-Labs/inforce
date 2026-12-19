"""Checks for the parts code is responsible for: no model calls, no key needed.

  python -m unittest discover tests
"""
import json, random, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "app")]
import server  # noqa: E402
import audit  # noqa: E402

DATE = "2026-11-24"
ST = server.stated(DATE)
NEW, OLD = next((n, o) for (n, o), k in ST.items() if k == "replaced")


def words(ad, start=40, n=10):
    return " ".join(server.BY_AD[ad]["text"].split()[start:start + n])


class Quotes(unittest.TestCase):
    def test_real_quote_found(self):
        self.assertTrue(server.quote_found(NEW, words(NEW)))

    def test_invented_quote_rejected(self):
        self.assertFalse(server.quote_found(NEW, "this sentence does not appear in any directive at all"))

    def test_quote_from_other_ad_rejected(self):
        other = next(a for a in server.BY_AD if len(server.norm(words(a)).split()) >= 4 and server.norm(words(a)) not in server.norm(server.BY_AD[NEW]["text"]))
        self.assertFalse(server.quote_found(NEW, words(other)))

    def test_too_short_rejected(self):
        self.assertFalse(server.quote_found(NEW, "the"))


class Verify(unittest.TestCase):
    R = {"date": DATE}

    def test_flags_and_removes(self):
        ans = {"in_force": [{"ad": OLD, "why": "", "quote": ""}, {"ad": "1999-99-99", "why": "", "quote": ""}],
               "links": [{"newer": OLD, "older": NEW, "kind": "replaced", "quote": "", "reason": ""}], "watch": []}
        out = server.verify(self.R, ans)
        self.assertIn(OLD, [i["ad"] for i in out["removed_by_code"]])
        self.assertEqual(out["removed_by_code"][0]["replaced_by"], NEW)
        self.assertIn("not a known AD", out["in_force"][0]["flags"])
        link = next(l for l in out["links"] if {l["newer"], l["older"]} == {NEW, OLD})
        self.assertEqual((link["newer"], link["older"]), (NEW, OLD), "the date decides direction")

    def test_future_ad_flagged(self):
        future = next(d["ad"] for d in server.CORPUS if d["date"] > "2020-01-01")
        out = server.verify({"date": "2010-01-01"}, {"in_force": [{"ad": future, "why": "", "quote": ""}], "links": [], "watch": []})
        self.assertIn("issued after the date", out["in_force"][0]["flags"])


class Tiers(unittest.TestCase):
    def test_votes_map_to_tiers(self):
        runs = [[{"ad": "a"}, {"ad": "b"}, {"ad": "c"}], [{"ad": "a"}, {"ad": "b"}], [{"ad": "a"}]]
        got = {x["ad"]: (x["votes"], x["tier"]) for x in server.vote(runs, lambda i: i["ad"])}
        self.assertEqual(got, {"a": (3, "trust"), "b": (2, "check"), "c": (1, "doubt")})

    def test_duplicates_in_one_run_count_once(self):
        got = server.vote([[{"ad": "a"}, {"ad": "a"}]], lambda i: i["ad"])
        self.assertEqual(got[0]["votes"], 1)

    def test_stated_is_certain(self):
        got = server.vote([[{"ad": "a", "source": "stated by FAA"}]], lambda i: i["ad"])
        self.assertEqual(got[0]["tier"], "certain")


class Sheets(unittest.TestCase):
    def test_parse_round_trip(self):
        ads = sorted(server.BY_AD)[:50]
        text = "\n".join(f"AD {a} complied 2020-01-01, next due 5000 cycles" for a in ads)
        self.assertTrue(set(ads) <= set(server.parse_sheet(text)))

    def test_code_finds_stated_supersession_and_unknowns(self):
        out = {(f["ad"], f["issue"]) for f in server.code_findings({"date": DATE}, [OLD, "2099-01-01"])}
        self.assertEqual(out, {(OLD, "superseded"), ("2099-01-01", "unknown")})


class AuditTest(unittest.TestCase):
    """The benchmark sheets must hold exactly the planted gaps, never touching unsettled orders."""

    def test_planted_gaps(self):
        docs = json.loads((ROOT / "data" / "corpus.json").read_text(encoding="utf8"))
        cases = json.loads((ROOT / "data" / "aircraft.json").read_text(encoding="utf8"))
        for c, s in zip(cases, audit.make_sheets(docs, cases)):
            t = {k: {x["id"] for x in s["truth"] if x["issue"] == k} for k in audit.ISSUES}
            self.assertFalse(t["missing"] & set(s["rows"]))
            self.assertTrue(t["superseded"] <= set(s["rows"]) and t["not_applicable"] <= set(s["rows"]))
            self.assertFalse(set(c["unknown"]) & set().union(*t.values()))
            self.assertEqual(set(s["correct"]), set(s["rows"]) - t["superseded"] - t["not_applicable"])

    def test_sheets_fixed_by_seed(self):
        docs = json.loads((ROOT / "data" / "corpus.json").read_text(encoding="utf8"))
        cases = json.loads((ROOT / "data" / "aircraft.json").read_text(encoding="utf8"))
        self.assertEqual(audit.make_sheets(docs, cases), audit.make_sheets(docs, cases))


class Fleets(unittest.TestCase):
    def test_fleet_of_model(self):
        self.assertEqual(server.fleet_of({"model": "737-800"}), "737")
        self.assertEqual(server.fleet_of({"model": "A321"}), "A320")

    def test_rows_say_what_the_directive_is_about(self):
        s = server.subject(server.BY_AD["2025-24-51"]) if "A320" in server.FLEETS else "pitch down"
        self.assertNotIn("Airbus SAS Airplanes", s)
        bare = {"title": "Airbus SAS Airplanes", "text": "This AD was prompted by reports of cracked fuselage frames. The FAA is issuing this AD."}
        self.assertEqual(server.subject(bare), "Prompted by reports of cracked fuselage frames")

    def test_each_fleet_has_its_own_history(self):
        for fl, corpus in server.FLEETS.items():
            docs, text = server.history("2030-01-01", fl)
            self.assertEqual(len(docs), len(corpus))
            self.assertTrue(all(server.BY_AD[d["ad"]] is d or server.BY_AD[d["ad"]]["ad"] == d["ad"] for d in docs))
        if "A320" in server.FLEETS:
            a = {d["ad"] for d in server.FLEETS["A320"]}
            msg = server.messages({"model": "A320", "date": "2026-01-01", "engine": "V2500"}, "Q")
            self.assertIn("Airbus A320 series", msg[1]["content"])
            self.assertIn("Airbus A318", msg[0]["content"])
            self.assertTrue(a, "A320 corpus loaded")





class Engines(unittest.TestCase):
    def test_engine_directives_loaded_and_labelled(self):
        eng = [d for d in server.CORPUS if d.get("kind") == "engine"]
        self.assertGreater(len(eng), 80)
        self.assertTrue(all(d["engines"] for d in eng))
        _, text = server.history(DATE)
        self.assertIn("engine AD: CFM56-7B", text)
        self.assertIn("airframe AD", text)

    def test_engine_follows_model_and_reaches_the_prompt(self):
        msg = server.messages({"model": "737-300", "date": DATE, "details": ""}, "Q")[1]["content"]
        self.assertIn("engines: CFM56-3", msg)
        msg = server.messages({"model": "737-800", "date": DATE, "details": "", "engine": "CFM56-7B"}, "Q")[1]["content"]
        self.assertIn("engines: CFM56-7B", msg)


if __name__ == "__main__":
    unittest.main()
