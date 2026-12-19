"""Draws the hand-drawn illustrations in docs/img for the README.

    python docs/draw.py

Needs Pillow and a handwriting font (Windows' Ink Free by default; set SKETCH_FONT to another .ttf).
Every number drawn here comes from saved runs or the benchmark files; see the README for sources.
"""
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "img"
FONT = os.environ.get("SKETCH_FONT", r"C:\Windows\Fonts\Inkfree.ttf")
S = 2                                   # draw at 2x, then scale down for smooth lines
PAPER, INK = (250, 247, 240), (34, 31, 38)
GREEN, BLUE, AMBER, RED, PURPLE, GREY = (46, 150, 96), (54, 104, 210), (206, 140, 22), (208, 78, 70), (124, 88, 206), (150, 146, 152)
TINT = {GREEN: (222, 242, 228), BLUE: (224, 233, 250), AMBER: (250, 238, 210), RED: (250, 225, 222), PURPLE: (236, 228, 250), GREY: (236, 234, 236), INK: (241, 238, 232)}


class Sketch:
    def __init__(self, w, h, seed=7):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * S, h * S), PAPER)
        self.d = ImageDraw.Draw(self.im)
        self.r = random.Random(seed)

    def font(self, size):
        return ImageFont.truetype(FONT, int(size * S))

    def _wobble(self, pts, amp):
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 18))
            bend = self.r.uniform(-amp, amp)
            for i in range(n + 1):
                t = i / n
                nx, ny = -(y1 - y0), x1 - x0
                L = math.hypot(nx, ny) or 1
                off = bend * math.sin(math.pi * t) + self.r.uniform(-amp, amp) * 0.25
                out.append(((x0 + (x1 - x0) * t + nx / L * off) * S, (y0 + (y1 - y0) * t + ny / L * off) * S))
        return out

    def line(self, pts, color=INK, width=2.2, amp=1.6, passes=2):
        for _ in range(passes):
            self.d.line(self._wobble(pts, amp), fill=color, width=int(width * S), joint="curve")

    def box(self, x, y, w, h, color=INK, fill=None, width=2.2):
        if fill:
            self.hatch(x, y, w, h, fill)
        self.line([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y + 1)], color, width)

    def hatch(self, x, y, w, h, color, gap=7):
        """Fills a box with a pale wash and loose diagonal strokes, like a highlighter."""
        self.d.rectangle([(x + 2) * S, (y + 2) * S, (x + w - 2) * S, (y + h - 2) * S], fill=TINT.get(color, color))
        for k in range(-int(h), int(w), gap * 2):
            a, b = (x + max(k, 0), y + max(-k, 0)), (x + min(k + h, w), y + min(h, w - k))
            if a[0] < b[0]:
                self.d.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=tuple(int(c * .55 + 255 * .45) for c in color), width=S)

    def circle(self, cx, cy, r, color=INK, width=2.2, fill=None):
        if fill:
            self.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=TINT.get(fill, fill))
        for p in range(2):
            pts, start = [], self.r.uniform(0, 6.3)
            for i in range(41):
                a = start + i / 40 * 2 * math.pi * 1.04
                rr = r + self.r.uniform(-1.2, 1.2)
                pts.append(((cx + rr * math.cos(a)) * S, (cy + rr * math.sin(a)) * S))
            self.d.line(pts, fill=color, width=int(width * S), joint="curve")

    def arrow(self, a, b, color=INK, width=2.2, curve=0, head=12):
        (x0, y0), (x1, y1) = a, b
        mx, my = (x0 + x1) / 2 - (y1 - y0) * curve, (y0 + y1) / 2 + (x1 - x0) * curve
        pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1) for t in [i / 12 for i in range(13)]]
        self.line(pts, color, width, amp=0.8)
        ang = math.atan2(y1 - pts[-2][1], x1 - pts[-2][0])
        for s in (-1, 1):
            self.line([(x1, y1), (x1 - head * math.cos(ang + s * 0.45), y1 - head * math.sin(ang + s * 0.45))], color, width, amp=0.3)

    def text(self, x, y, s, size=22, color=INK, anchor="la"):
        self.d.text((x * S, y * S), s, font=self.font(size), fill=color, anchor=anchor)

    def lines(self, x, y, rows, size=20, color=INK, gap=1.3, anchor="la"):
        for i, s in enumerate(rows):
            self.text(x, y + i * size * gap, s, size, color, anchor)

    def underline(self, x, y, w, color=INK):
        self.line([(x, y), (x + w, y + self.r.uniform(-2, 2))], color, 2.6, amp=1.2)

    def page(self, x, y, w=34, h=44, color=INK, fill=None):
        """A small document with a folded corner and text lines."""
        self.box(x, y, w, h, color, fill, width=1.8)
        for k in range(4):
            self.line([(x + 6, y + 10 + k * 8), (x + w - 6 - (k == 3) * 10, y + 10 + k * 8)], GREY, 1.2, amp=0.4, passes=1)

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        self.im.resize((self.w, self.h), Image.LANCZOS).save(OUT / name, optimize=True)
        print("wrote", OUT / name)


def title(k, s, sub=None):
    k.text(40, 30, s, 38)
    k.underline(40, 78, min(len(s) * 15, k.w - 80), RED)
    if sub:
        k.text(40, 90, sub, 21, GREY)


def problem():
    k = Sketch(1400, 620, 3)
    title(k, "Thirty years of paper, and the answer is spread across all of it", "778 Boeing 737 directives since 1995 (airframe + engines), about 1.3M tokens. They keep replacing each other.")
    y0 = 360
    k.arrow((60, y0), (1330, y0), INK, 2.4, head=16)
    for yr in range(1995, 2027, 5):
        x = 80 + (yr - 1995) / 31 * 1200
        k.line([(x, y0 - 8), (x, y0 + 8)], INK, 2)
        k.text(x, y0 + 16, str(yr), 20, INK, "ma")
    r = random.Random(5)
    for i in range(46):
        x = 80 + i / 45 * 1200 + r.uniform(-6, 6)
        k.page(x - 14, y0 - 70 - r.randint(0, 3) * 16, 26, 34, GREY)
    pts = {"1999": 80 + 4.2 / 31 * 1200, "2004": 80 + 9.7 / 31 * 1200, "2013": 80 + 18.5 / 31 * 1200}
    for name, x in pts.items():
        k.page(x - 18, 150, 38, 50, BLUE, BLUE)
        k.text(x, 210, name, 20, BLUE, "ma")
    k.text(pts["2013"] + 40, 160, "(how a chain looks)", 17, GREY)
    k.arrow((pts["2004"] - 22, 172), (pts["1999"] + 24, 172), RED, 2.4, curve=0.18)
    k.text((pts["1999"] + pts["2004"]) / 2, 112, "revises", 20, RED, "ma")
    k.arrow((pts["2013"] - 22, 172), (pts["2004"] + 24, 172), RED, 2.4, curve=0.12)
    k.text((pts["2004"] + pts["2013"]) / 2, 116, "cancels part of", 20, RED, "ma")
    ax = 1210
    k.circle(ax, 190, 70, PURPLE, 2.4, PURPLE)
    k.lines(ax, 150, ["a 737-800", "today:", "which still", "apply?"], 20, PURPLE, 1.15, "ma")
    k.lines(60, 450, ["A planner has to know which of these orders still binds one aircraft on one date.",
                      "That is rarely written in any one document: it has to be worked out from everything issued since.",
                      "The dangerous gap on a status sheet is the directive that is missing. Nothing on the sheet points to it."], 22, INK, 1.45)
    k.save("problem.png")


def pipeline():
    k = Sketch(1500, 700, 11)
    title(k, "How InForce answers one question", "One aircraft, one date. The whole history goes in every request; code checks what comes back.")
    y = 190
    k.box(40, y, 220, 150, PURPLE, PURPLE)
    k.lines(150, y + 22, ["Aircraft", "737-300", "CFM56-3", "18 Jun 2006"], 22, INK, 1.25, "ma")
    k.arrow((265, y + 75), (325, y + 75))
    k.box(330, y - 20, 270, 190, BLUE, BLUE)
    for i in range(5):
        k.page(345 + i * 46, y - 5 + (i % 2) * 6, 34, 44, BLUE)
    k.lines(465, y + 62, ["Every directive", "issued by that date", "(airframe + engine)", "~1.3M tokens"], 20, INK, 1.25, "ma")
    k.arrow((605, y + 75), (665, y + 75))
    k.box(670, y - 40, 330, 250, INK)
    k.text(835, y - 28, "Savant, 4M context", 24, INK, "ma")
    names = ["airframe, oldest third", "airframe, middle third", "airframe, newest third", "engine directives", "links between ADs"]
    for i, n in enumerate(names):
        yy = y + 10 + i * 36
        for r in range(3):
            k.circle(700 + r * 22, yy + 10, 8, [GREEN, BLUE, AMBER][r], 1.6, [GREEN, BLUE, AMBER][r])
        k.text(772, yy, n, 19)
    k.text(835, y + 192, "5 narrow questions x 3 runs = 15 requests", 18, GREY, "ma")
    k.arrow((1005, y + 75), (1065, y + 75))
    k.box(1070, y - 20, 390, 190, GREEN, GREEN)
    k.text(1265, y - 8, "Code checks (no model)", 22, INK, "ma")
    k.lines(1090, y + 30, ["+ quote found word for word in the FAA text", "+ AD number exists, issued by that date",
                            "+ newer AD has the later date", "+ replacements the FAA states are applied",
                            "+ agreement counted: trust / check / doubt"], 17.5, INK, 1.45)
    k.arrow((1265, y + 175), (1265, y + 260), INK, 2.4)
    k.box(940, y + 265, 520, 150, INK)
    k.text(1200, y + 278, "What the planner sees", 22, INK, "ma")
    for i, (lab, c) in enumerate([("certain", GREEN), ("trust", BLUE), ("check", AMBER), ("doubt", RED), ("invisible to search", PURPLE)]):
        xx = 960 + (i % 3) * 165
        yy = y + 320 + (i // 3) * 44
        k.box(xx, yy, 150, 32, c, c, 1.6)
        k.text(xx + 75, yy + 4, lab, 18, INK, "ma")
    k.box(40, y + 265, 840, 150, AMBER)
    k.text(60, y + 278, "Why the cache matters", 22)
    k.lines(60, y + 314, ["Every request starts with the same history, word for word.",
                          "Request 1 reads it (about $0.13); requests 2 to 15 reuse it at a tenth of the price.",
                          "A full report for a 737-800: 15 requests, about 34 minutes, $0.40."], 19, INK, 1.4)
    k.save("pipeline.png")


def request():
    k = Sketch(1300, 760, 21)
    title(k, "What goes into one request", "Fleet check: 737-800 with CFM56-7B engines on 24 Nov 2026. 1.29M prompt tokens.")
    x, w = 80, 620
    k.box(x, 130, w, 50, GREY, GREY)
    k.text(x + 16, 142, "system: you are a maintenance records assistant...", 20)
    k.box(x, 190, w, 420, BLUE, BLUE)
    k.text(x + 16, 202, "DIRECTIVES", 24)
    rows = ["[AD 1995-01-06 | 1995-01-09 | airframe AD]  summary + rule text",
            "[AD 1995-06-05 | 1995-03-21 | airframe AD]  ...",
            "   ... in date order ...",
            "[AD 2004-18-06 | 2004-09-08 | airframe AD]  fuselage lap joints ...",
            "   ... in date order ...",
            "[AD 2026-22-14 | 2026-11-24 | engine AD: CFM56-7B]  ..."]
    k.lines(x + 16, 250, rows, 17.5, INK, 2.1)
    k.text(x + 16, 520, "778 directives, oldest first", 20, BLUE)
    k.text(x + 16, 550, "END OF DIRECTIVES", 22)
    k.box(x, 620, w, 50, PURPLE, PURPLE)
    k.text(x + 16, 632, "AIRCRAFT: Boeing 737-800, engines CFM56-7B, date 2026-11-24", 18)
    k.box(x, 680, w, 50, AMBER, AMBER)
    k.text(x + 16, 692, "QUESTION: list only airframe ADs issued 2013 to 2026 ...", 18)
    bx = x + w + 30
    k.line([(bx, 135), (bx + 14, 135), (bx + 14, 665), (bx, 665)], RED, 2.6)
    k.lines(bx + 34, 330, ["identical prefix", "in all 15 requests", "-> served from the cache"], 24, RED, 1.3)
    k.lines(bx + 34, 470, ["99%+ of the tokens", "are the history itself"], 22, INK, 1.3)
    k.arrow((bx + 30, 705), (bx + 10, 705), AMBER)
    k.lines(bx + 34, 690, ["only this line changes"], 22, AMBER)
    k.save("request.png")


def split():
    k = Sketch(1400, 560, 31)
    title(k, "What breaks when the history is split", "Southwest replay: a 737-300 on 18 Jun 2006, the first day of the missed inspections.")
    y, x0, W = 230, 60, 1280
    k.text(x0, y - 50, "All 289 directives issued by that date (Savant reads every one)", 22, BLUE)
    import json, sys
    sys.path.insert(0, str(OUT.parent.parent / "app"))
    import server                          # the real 128K search window for this aircraft and date
    run = json.loads((server.ROOT / "runs" / "demo-737-300-2006-06-18-replay.json").read_text(encoding="utf8"))
    ids = [d["ad"] for d in server.history(run["date"])[0]]
    hits = server.search_window(run)
    window = {i for i, a in enumerate(ids) if a in hits}
    target = ids.index("2004-18-06")
    assert len(ids) == 289 and len(window) == 62 and target not in window
    for i in range(289):
        x = x0 + i / 288 * W
        c = PURPLE if i in window else GREY
        hgt = 46 if i in window else 34
        k.d.line([(x * S, (y + 50 - hgt / 2) * S), (x * S, (y + 50 + hgt / 2) * S)], fill=c, width=int(2.2 * S))
    k.box(x0 - 10, y, W + 20, 100, BLUE)
    tx = x0 + target / 288 * W
    k.d.line([(tx * S, (y + 14) * S), (tx * S, (y + 86) * S)], fill=RED, width=int(5 * S))
    k.circle(tx, y + 50, 26, RED, 2.6)
    k.arrow((tx - 120, y + 190), (tx - 24, y + 74), RED, 2.4, curve=0.15)
    k.lines(tx - 420, y + 200, ["AD 2004-18-06: repeat fuselage", "inspections every 4,500 cycles.", "In force in 3 of 3 runs, quote verified.",
                                "Not among the 62 a 128K search shows."], 20, RED, 1.3)
    k.text(x0, y + 120, "purple = the 62 directives a 128K search for this aircraft shows the model (real positions, oldest left)", 20, PURPLE)
    k.lines(x0, y + 190 + 0, ["118 of the 155 answers depend on a directive", "the search never puts in front of the model.",
                          "The app marks each one: invisible to 128K search."], 23, INK, 1.35)
    k.save("split.png")


def trust():
    k = Sketch(1300, 600, 41)
    title(k, "Asking three times turns agreement into a trust label", "Runs 2 and 3 come from the cache, so each costs about a tenth of the first.")
    cols = ["run 1", "run 2", "run 3"]
    items = [("AD 2004-18-06", [1, 1, 1], "trust", BLUE, "89%"), ("AD 1999-04-23", [1, 0, 1], "check", AMBER, "69%"),
             ("AD 1998-22-10", [0, 0, 1], "doubt", RED, "28%"), ("1995-01-06R1 replaces 1995-01-06", [1, 1, 1], "certain", GREEN, "stated by FAA")]
    for j, c in enumerate(cols):
        k.text(420 + j * 110, 130, c, 22, INK, "ma")
    for i, (ad, v, lab, c, acc) in enumerate(items):
        y = 180 + i * 88
        k.text(60, y + 8, ad, 24 if len(ad) < 20 else 17)
        for j, on in enumerate(v):
            if on:
                k.circle(420 + j * 110, y + 22, 20, c, 2.2, c)
                k.line([(410 + j * 110, y + 22), (418 + j * 110, y + 31), (432 + j * 110, y + 12)], c, 2.6, amp=0.4)
            else:
                k.circle(420 + j * 110, y + 22, 20, GREY, 1.6)
        k.arrow((660, y + 22), (740, y + 22))
        k.box(760, y, 150, 44, c, c)
        k.text(835, y + 7, lab, 24, INK, "ma")
        k.text(940, y + 8, ("right " + acc + " of the time") if "%" in acc else acc, 22, c)
    k.lines(60, 545, ["Labels from the Southwest replay. Accuracy by agreement is from the link benchmark (5 aircraft, 3 runs)."], 19, GREY)
    k.save("trust.png")


def audit():
    k = Sketch(1400, 620, 51)
    title(k, "Auditing a status sheet: the three gaps", "Fleet check: a 174-row sheet with 13 planted gaps, read with the whole history.")
    k.box(60, 140, 360, 420, INK)
    k.text(240, 152, "status sheet (first rows)", 22, INK, "ma")
    rows = ["1995-23-10, tracked", "1997-18-06, tracked", "1998-03-10, tracked", "1998-13-12R1, tracked", "  ... 174 rows ...", "2001-06-15, tracked", "2002-06-03, tracked"]
    k.lines(80, 196, rows, 20, INK, 1.75)
    k.arrow((440, 350), (540, 350), INK, 2.6)
    gaps = [("Missing", "applies, but is not on the sheet", "4 of 6 planted caught", RED),
            ("Superseded", "replaced, but still tracked", "4 of 4 caught", AMBER),
            ("Not applicable", "never applied to this aircraft", "3 of 3 caught", PURPLE)]
    for i, (h, d, n, c) in enumerate(gaps):
        y = 140 + i * 140
        k.box(560, y, 520, 116, c, c)
        k.text(580, y + 12, h, 28, INK)
        k.text(580, y + 52, d, 21)
        k.text(1060, y + 84, n, 20, c, "ra")
    k.lines(1110, 170, ["Search starts from", "what is on the sheet.", "", "A missing directive", "matches nothing",
                        "there, so only a", "whole-history read", "can find it."], 21, RED, 1.3)
    k.text(560, 572, "26 more findings were rejected by code: their quotes or dates did not check out.", 19, GREY)
    k.save("audit.png")


def architecture():
    k = Sketch(1500, 720, 61)
    title(k, "The parts, and how they talk", "Python standard library server, one-file app, React landing page, static copy for hosting.")
    def node(x, y, w, h, head, rows, c):
        k.box(x, y, w, h, c, c)
        k.text(x + w / 2, y + 10, head, 23, INK, "ma")
        k.lines(x + 14, y + 46, rows, 17.5, INK, 1.35)
    node(40, 140, 300, 150, "fetch.py", ["Federal Register API", "-> data/docs/*.txt", "airframe + engine ADs"], GREY)
    node(40, 330, 300, 170, "corpus", ["app/corpus_full.json", "778 ADs, summary + rule", "stated replacements", "parsed by code"], BLUE)
    node(420, 230, 360, 300, "app/server.py", ["build the request (same prefix)", "15 cached Savant calls", "verify quotes and dates",
                                               "vote: trust / check / doubt", "audit a sheet (csv, xlsx)", "search window (BM25 128K)",
                                               "what changed between checks", "saves runs as JSON"], INK)
    node(860, 140, 280, 120, "SubQ API", ["subq-savant-1.4", "4M context, cached input"], PURPLE)
    node(860, 330, 280, 150, "app/runs/*.json", ["every answer saved", "raw runs kept", "for re-scoring"], AMBER)
    node(1200, 140, 260, 170, "app/index.html", ["checks, evidence", "audit, links, ask", "what changed, export"], GREEN)
    node(1200, 350, 260, 150, "landing/", ["React + Vite", "+ Tailwind", "the front door"], GREEN)
    node(860, 540, 600, 130, "build_static.py -> site/", ["landing + app + featured runs as JSON", "no key, no server: any static host"], GREY)
    k.arrow((190, 292), (190, 328))
    k.arrow((342, 410), (418, 390))
    k.arrow((782, 300), (858, 210), INK, curve=0.1)
    k.arrow((858, 230), (784, 320), PURPLE, curve=0.1)
    k.arrow((782, 420), (858, 410))
    k.arrow((1198, 230), (784, 280), GREEN, curve=-0.05)
    k.text(990, 286, "/api/*", 18, GREEN, "ma")
    k.arrow((1330, 348), (1330, 314), GREEN)
    k.arrow((1000, 482), (1000, 538))
    k.lines(40, 560, ["No database, no framework:", "the app runs on Python 3.11", "with nothing to install."], 21, INK, 1.35)
    k.save("architecture.png")


if __name__ == "__main__":
    for f in (problem, pipeline, request, split, trust, audit, architecture):
        f()
