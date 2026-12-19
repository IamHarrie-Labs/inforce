# InForce

*Which airworthiness directives are in force for this Boeing 737 or Airbus A320, on this date?*

**Try it, no key needed: [tryinforce.vercel.app](https://tryinforce.vercel.app)**

**Watch the 94-second film: [on X](https://x.com/IamHarrie/status/2134170988547920264)**

InForce reads every airworthiness directive the FAA has issued since 1995 for a whole fleet, the Boeing 737 or the Airbus A320 family, airframe and engine, in a single request to SubQ's Savant model. It answers that question for one aircraft on one date. It audits the aircraft's status sheet against the answer, and it says, for every answer, how much it should be trusted.

<p align="center"><img src="docs/img/screens/landing.png" alt="The InForce landing page: Every directive. One request." width="900"></p>

**In one paragraph.** The history is 778 directives and about 1.3 million tokens for the 737, and 723 directives and about 1.0 million tokens for the A320 family. The answer depends on how directives decades apart replace one another. InForce sends all of it to the model in every request. It asks five narrow questions, three times each, from the cache. It then lets ordinary code check every quote, date and stated replacement. The app shows each answer with the FAA's own words, a trust label earned by agreement between runs, and a mark where a 128K search would never have shown the model the directive at all. On a real case, the day one airline began flying 737s without fuselage inspections the FAA had ordered, InForce lists the overdue directive as in force in all three runs. A 128K search for that aircraft does not contain it.

## Contents

1. [Why we care about this question](#why-we-care-about-this-question)
2. [What you see](#what-you-see)
3. [How it works](#how-it-works)
4. [Architecture](#architecture)
5. [What we found](#what-we-found)
6. [Design](#design)
7. [What this is not](#what-this-is-not)
8. [Try it](#try-it)
9. [Repository map](#repository-map)
10. [Checking our work](#checking-our-work)

## Why we care about this question

<p align="center"><img src="docs/img/problem.png" alt="Hand-drawn timeline of directives from 1995 to 2026, with a chain of revisions between 1999, 2004 and 2013" width="900"></p>

An airworthiness directive is a legally binding order: inspect this, replace that, by this date. Every 737 must comply with every directive that applies to it. Since 1995 there have been 778 of them for the 737 family once the engines are counted, about 1.3 million tokens of text. They do not stand alone. A directive issued in 2013 may cancel part of one issued in 2004, which itself revised one from 1999. Whether a given order still binds a given aircraft is rarely written in any single document. It has to be worked out from the whole history.

The people who do this work, maintenance planners and records teams, keep it on status sheets. Auditors look for three kinds of gap: a directive that applies but was left off, a directive still tracked although it was replaced, and a directive that never applied to that aircraft. We think the first is the most dangerous, and also the hardest to find. A search starts from what is on the sheet, and a directive that is missing matches nothing there.

This is a real case, not a hypothetical one. In 2006 and 2007 one airline flew 46 older 737s, on nearly 60,000 flights, without the repeat fuselage crack inspections the FAA had required in September 2004 (Associated Press, March 2008). The FAA proposed what was then its largest civil penalty. Six of those aircraft were later found to have cracks.

## What you see

The app opens on three saved checks, so anyone can explore it without a key.

**A check.** One aircraft on one date: what may apply, how much of the answer a 128K model could even have held, and what it cost.

<p align="center"><img src="docs/img/screens/run.png" alt="A check for a 737-300 on 18 June 2006: 115 directives may apply, 118 of 155 answers depend on a directive a 128K search would never have shown" width="900"></p>

The bar under the headline is the whole history. The red sliver at its left is what a 128K-context model can hold. The four tiles give the count of directives that may apply, the links between directives, the share of quotes code found word for word, and the cost. Below them, tabs keep the page short: *Overview*, *In force*, *Audit records*, *Links*, *Check first*, *What changed* and *Ask*. Each list filters by trust label and by *invisible to search*, and searches by AD number or words.

**The story, told by the app.** New visitors can press *Play the story* (or open `/southwest?tour=1`, where the landing page sends them). Nine short scenes drive the real app: the news case, the date, the one request, thirty years of directives playing on the timeline, AD 2004-18-06 arriving in September 2004, its evidence opening, the context dial dropping to 128K where the directive is not shown, larger windows that still lose answers, and a final scene saying plainly what we do and do not claim. It advances on its own; ← → step, space pauses, Esc leaves you in the app at that point to explore. With reduced motion set, it skips the animation.

**Five ways to see a check.** A check opens on *Overview*, which turns the answer into pictures you can explore. Every one is drawn from the saved check, with no extra model call.

*Time slider.* Every directive issued up to the date, placed on a timeline. Drag the date, or press play, and watch directives come into force and get replaced. On the Southwest replay, 115 are in force on the day and 34 earlier ones had already been replaced.

<p align="center"><img src="docs/img/screens/timeline.png" alt="Time slider: every directive from 1995 to 2006, coloured by trust label, with counts of in force, replaced and issued" width="900"></p>

*Context map and context dial.* This is the judges' question, "what breaks when the input is split?", answered for this check. Each sliver is one directive in its real place in the request, and each arc is a link between two directives. Choose a context size from 32K to 1M. The strip lights up what a search of that size would retrieve, and links whose ends it cannot both show turn red. On the replay, a 128K search supports 37 of 155 answers. For today's 737-800, even a 1M-token window filled by search supports 198 of 335. Only the whole history, in order, supports all of them.

<p align="center"><img src="docs/img/screens/context.png" alt="Context map: 289 directives as slivers in prompt order with links drawn as arcs; at 128K, 118 of 155 answers lose their evidence" width="900"></p>

*Aircraft map.* Where on the aircraft the directives act: fuselage, wings, fuel, engines, landing gear, tail, doors, cabin, flight deck. Shading shows directives in force, those invisible to search, or audit findings. Click a zone for its list. Zones are assigned by code from keywords in each directive's FAA summary, so the map is for finding your way, not an engineering reference.

<p align="center"><img src="docs/img/screens/aircraft.png" alt="Aircraft map of a 737-800 shaded by directives in force per zone, with the engine zone's directives listed" width="900"></p>

*The report.* One printable document a records manager can hand to an auditor. It opens with a hand-drawn sketch of the whole check: what went in, how much a 128K model could hold, the trust split, where on the aircraft, the audit and the easy-to-miss directives. Then come the numbers, and the audit gaps grouped by kind and sorted by trust, each with the FAA quote and whether code found it. A short method note ends it. It prints or saves as a PDF, and the sketch downloads on its own as a PNG for a slide or a post.

<p align="center"><img src="docs/img/screens/report.png" alt="The report for the 737-800 check: the hand-drawn sketch at the top, then headline numbers and the audit gaps with FAA quotes" width="820"></p>

**The evidence for one answer.** Click any row, or open a link such as `/southwest?ad=2004-18-06`, which a planner can send to a colleague.

<p align="center"><img src="docs/img/screens/evidence.png" alt="Evidence panel for AD 2004-18-06: trust 3 of 3, invisible to 128K search, the FAA's own words with the quote verified" width="900"></p>

The evidence panel answers the questions a careful reader would ask, in order:

- **Should I trust this?** The label and the run count.
- **Why does it apply?** The model's reason.
- **Where does it say so?** The FAA's own words, with a tick only if code found them in that directive's text.
- **Would a smaller tool have caught it?** Whether a 128K search would have shown this directive.
- **What came before and after it?** The directive's family across the years.

↑ and ↓ step through the list without closing the panel.

**An audit.** Paste or drop a status sheet (text, CSV or Excel). The findings come back in the same list-and-evidence form. The saved fleet check also shows how many planted gaps were caught.

<p align="center"><img src="docs/img/screens/audit.png" alt="Audit of a 174-row status sheet: 41 findings, 4 of 6 planted missing caught, 4 of 4 superseded, 3 of 3 not applicable" width="900"></p>

**Why one request.** A page with the benchmark and the measured facts, for the reader who wants the argument rather than the tool.

<p align="center"><img src="docs/img/screens/proof.png" alt="The Why one request page with benchmark bars" width="900"></p>

## How it works

<p align="center"><img src="docs/img/pipeline.png" alt="Hand-drawn pipeline: aircraft and date, every directive issued by that date, Savant with five narrow questions times three runs, code checks, and the labels a planner sees" width="950"></p>

### One request holds the whole history

<p align="center"><img src="docs/img/request.png" alt="Hand-drawn anatomy of one request: system line, every directive in date order, the aircraft, the question" width="820"></p>

Every request has the same shape ([`messages()` in app/server.py](app/server.py)):

1. **A short system line** saying the model is a maintenance records assistant.
2. **Every directive issued up to the date asked about,** oldest first. Each has a one-line header (AD number, date, airframe or which engine family) followed by its summary and rule text, cleaned by code. For today's 737-800 that is 778 directives and 1.29M tokens. For today's A320 it is 723 directives and about 1.0M.
3. **The aircraft:** model, engines, date and any details the user gave (line number, modifications).
4. **One narrow question,** with a strict JSON schema for the answer.

Everything before the question is identical, character for character, across all fifteen requests of a check and every follow-up question. So the first request reads the history, and the rest are served from SubQ's prompt cache at a tenth of the input price.

### Why narrow questions

Asked for one long list over 778 directives, the model stopped early: three runs listed 97, 87 and 40. So a check asks five narrow questions over the same whole history:

| Question | Lists only | Still reads |
|---|---|---|
| Airframe, oldest third | airframe directives in the first third of the history by size | everything, to judge if each was later replaced |
| Airframe, middle third | the middle third | everything |
| Airframe, newest third | the newest third, up to the date | everything |
| Engines | directives for the engine family fitted | everything |
| Links | which directives replace or change which, and what to check first | everything |

Each question runs three times: 15 requests, 3 at a time once the cache is warm. Each raw answer is written to disk as it arrives. If the API times out part-way, running the same check again asks only for the answers that are missing. An answer that comes back nearly empty, a failure mode we saw, is asked again once from the cache.

### What code checks, so the model does not have to be believed

| The model does (it needs the whole history at once) | Code checks (no model involved) |
|---|---|
| Which directives may apply to this model, line number, engines and configuration | Every quote really appears, word for word, in that directive's FAA text |
| Which directives replace or change others where the FAA does not say so | The newer directive is the one with the later date |
| What a planner should check first | Every AD number exists and was issued by the date asked about |
| Follow-up questions, answered from the cached history | Links the FAA states outright are added, and directives it says were replaced are removed |
| Which directives a status sheet is missing, and which on it do not apply | Replaced directives the FAA names outright, and unknown AD numbers |
| Three runs per answer, from the cache | Counting agreement, and labelling each answer *trust*, *check* or *doubt* |

We find this division of labour important. A language model can be fluent and wrong. A quote that code has found in the source text is a much stronger statement than a quote that merely sounds right.

### Turning agreement into trust

<p align="center"><img src="docs/img/trust.png" alt="Hand-drawn chart: three runs per answer; 3 of 3 is trust, 2 of 3 check, 1 of 3 doubt, stated by the FAA certain" width="820"></p>

| Label | Meaning | How often right (link benchmark) |
|---|---|---|
| *certain* | the FAA states it outright; added by code | by construction |
| *trust* | all 3 runs gave it, and code found the quote | 89% (on agreement alone) |
| *check* | 2 of 3 runs, or all 3 but code could not find the quote | 69% (on agreement alone) |
| *doubt* | 1 of 3 runs | 28% |
| *invisible to search* | the answer rests on a directive a 128K search for this aircraft would not show | (a property, not a vote) |

### Auditing a sheet

<p align="center"><img src="docs/img/audit.png" alt="Hand-drawn audit: a status sheet on the left; missing, superseded and not applicable findings on the right" width="900"></p>

The sheet is parsed by code: any text, CSV or Excel file with AD numbers, matched to the corpus including revisions (R1, R2). Two questions then run over the whole history plus the sheet. One asks what is missing; the other asks about the sheet's own rows (replaced, or never applicable). Code adds the replacements the FAA states outright and rejects findings whose quotes or dates do not hold. On the saved fleet check it rejected 26.

### A full check, step by step

```mermaid
sequenceDiagram
    autonumber
    participant U as Planner (browser)
    participant S as app/server.py
    participant Q as SubQ Savant API
    participant D as app/runs/*.json
    U->>S: POST /api/report {model, engines, date, details}
    S-->>U: {job}
    S->>Q: request 1: whole history + question 1 (fills the cache)
    Q-->>S: JSON answer
    par 14 more requests, 3 at a time, from the cache
        S->>Q: same history + question k
        Q-->>S: JSON answer
    end
    S->>S: check quotes, dates, stated replacements
    S->>S: vote across runs: certain / trust / check / doubt
    S->>S: mark answers outside the 128K search window
    S->>D: save the run (raw answers kept)
    loop every few seconds
        U->>S: GET /api/job/{id}
        S-->>U: stage, done of total
    end
    U->>S: GET /api/run/{id}
    S-->>U: report, links, audit, search window, AD dates
```

## Architecture

<p align="center"><img src="docs/img/architecture.png" alt="Hand-drawn architecture: fetch.py, corpus, app/server.py, SubQ API, saved runs, the app, the landing page and the static build" width="950"></p>

```mermaid
flowchart LR
    FR[(Federal Register API)] -->|fetch.py, fetch_engines.py,<br/>fetch_a320.py| DOCS[data/docs/*.txt]
    DOCS -->|parsed by code| CORPUS[app/corpus_full.json, 737: 778 directives<br/>app/corpus_a320.json, A320: 723 directives]
    CORPUS --> SERVER[app/server.py<br/>Python standard library]
    SERVER <-->|one request per question,<br/>same cached prefix| SAVANT[SubQ Savant<br/>subq-savant-1.4, 4M context]
    SERVER --> RUNS[(app/runs/*.json)]
    APP[app/index.html<br/>one-file app] <-->|/api/*| SERVER
    LANDING[landing/<br/>React + Vite + Tailwind] -->|links into| APP
    RUNS -->|build_static.py| SITE[site/<br/>landing + app + saved runs]
    SEARCH[search.py BM25] -->|128K window per aircraft| SERVER
```

A few choices, and why we made them:

- **No dependencies for the app.** The server is Python 3.11's standard library. It holds both fleets in memory (about 10MB of cleaned text) and serves the app, the API and the landing page. Anyone can run it from a clean checkout.
- **Saved runs are the database.** Every check is one JSON file holding the question, the raw answers from every run, the voted report, audits and follow-ups. That makes every number in this README traceable to a file, and lets us re-score old answers when the checking code improves, without paying for new model calls.
- **The search window is computed, not claimed.** For each check, [search.py](search.py) builds the BM25 query a retrieval system would use for that aircraft. It fills 128K tokens with the best matches, and the server marks every answer whose directive is outside that set.
- **A static copy for anyone.** [build_static.py](build_static.py) writes the landing page, the app and the featured runs into `site/` as plain files. The app detects that it has no server and reads `data/*.json` instead of `/api/*`.

### API

| Method and path | What it does |
|---|---|
| `GET /api/info` | models, engine families, saved checks (featured first), whether a key is set |
| `GET /api/run/{id}` | one check, with the invisible-to-search marks, AD dates, the timeline (every directive's place in the request, its zone and whether search retrieves it) and the context dial (answers supported at 32K to 1M) |
| `GET /api/diff?a={id}&b={id}` | what changed between two checks of the same aircraft: newly in force, no longer in force (and what replaced it), new links |
| `GET /api/sample/{id}` | a sample status sheet for that aircraft, with planted gaps |
| `POST /api/report` | start a check: `{model, engine, date, details}` returns `{job}` |
| `POST /api/audit` | audit a sheet against a check: `{run, sheet}` or an Excel file as base64 |
| `POST /api/ask` | a follow-up question, answered from the cached history with quotes |
| `GET /api/job/{id}` | progress of a running job |

Without `SUBQ_API_KEY`, the three POST routes refuse at once with a plain message. Saved checks still open.

## What we found

### When the history is split, most of the answer is out of view

<p align="center"><img src="docs/img/split.png" alt="Hand-drawn bar of 289 directives; the 62 in a 128K search window marked in purple at their real positions; AD 2004-18-06 circled outside them" width="900"></p>

For the Southwest case, we asked InForce about a 737-300 on 18 June 2006, the first day of the missed inspections. It lists the September 2004 fuselage directive (AD 2004-18-06) as in force, in all three runs, with its FAA quote verified. We matched that directive to the news report by its date and its 4,500-cycle inspection interval. The report does not give the number, and we do not have the airline's own records. What the replay shows is what the FAA's text required of such an aircraft on that day.

We then asked what a conventional system would have seen. A 128K-token search for that aircraft shows the model 62 of the 289 directives issued by that date, and AD 2004-18-06 is not among them. That is not unusual. On the same replay, **118 of 155 answers** depend on a directive that search never puts in front of the model. The app marks every such answer *invisible to 128K search*, one by one, so you can check the claim yourself.

Four further measurements come from saved answers, with no extra model calls ([proof.py](proof.py), [data/proof.json](data/proof.json)):

1. **Search rarely sees both ends of a link.** The best 128K of search results holds both directives of a true link only 24 times in 267 (9%).
2. **The evidence is far apart.** 67 of 139 links join directives more than 128K tokens apart in the one-request prompt, and 7 are more than 500K apart.
3. **Summaries drop what matters.** Where Savant and a summarise-then-compare pipeline disagree, Savant's extra links are right 75% of the time (18 of 24), the pipeline's 33% (10 of 30).
4. **Agreement is informative.** Links Savant gives in all 3 runs are right 89% of the time; in 2 runs, 69%; in 1 run, 28%.

Facts 3 and 4 were analysed after our pre-registered test, and we label them that way.

### A careful pipeline comes close, and we think that should be said plainly

Before building the app we ran a controlled test ([BENCHMARK.md](BENCHMARK.md); all code and answers are in this repository). It used the same model and the same 683 airframe directives, with **every stated link removed**, so links had to be inferred from the content. There were five aircraft, from a 737-200 in 2004 to a 737-800 in 2026, with three runs each, scored against the FAA's own statements.

| Method | Links found (F1) | Calls per aircraft | Cost per aircraft |
|---|---|---|---|
| **Savant, one request** | **75%** | 1 | $0.05 |
| Summarise each directive, then compare summaries in 128K | 73% | about 450 | $0.33 |
| Search, best matches that fit in 128K | 15% | 1 | $0.02 |

Search fails clearly. The summarise pipeline does not: it comes within two points. It needs a call per directive, costs about six times as much, and has to be redesigned for each new kind of question. Its first version also failed silently. 106 of 683 summaries came back as a bare title, and it scored 56% until we noticed.

We had fixed a rule in advance: keep the claim of higher accuracy only if Savant beat the best split-up method by 10 points. It beat it by 2, so **we do not claim higher accuracy**. What we do claim is narrower: one request gives a near-best answer with far less machinery, and it can take a new question without a new pipeline.

### The records audit: ahead, but not by the margin we set

[audit.py](audit.py) builds a status sheet for each test aircraft from the FAA answer key and plants 26 known gaps in each: 10 applicable directives left off, 8 replaced directives still tracked, and 8 directives for other models. Every stated link is hidden, and the same three methods are run three times. The pass rule was written into the file before any model saw a sheet.

| Method | Gaps caught (of 130) | Precision | F1 | Missing found (of 50) | Replaced (of 40) | Wrong model (of 40) | Correct rows wrongly flagged | Cost per answer |
|---|---|---|---|---|---|---|---|---|
| **Savant, one request** | **103** | 66% | **72%** | **36** | **28** | **39** | 3.4% | $0.04 |
| Summarise each directive, then compare | 93 | 67% | 69% | 31 | 25 | 37 | 2.7% | $0.33 |
| Search, best 128K | 31 | 61% | 34% | 19 | 5 | 7 | 0.3% | $0.01 |

Savant led the pipeline by 3 points of F1, against a rule of 10, and caught 10 more gaps. The 95% range of its lead in gaps caught is +1 to +15 points. It is ahead, but not by the margin we said we would require, so by our own rule the result is **no clear advantage**. After the fact, and outside the rule: findings Savant gave in all 3 runs were right 79% of the time (79 of 100), in 2 runs 43% (24 of 56), and in 1 run 8% (9 of 112). These numbers are why the app labels every finding.

### Narrow questions were worth their cost

With the engine directives added (JT8D, CFM56-3, CFM56-7B and LEAP-1B: 778 directives, about 1.3M tokens), we measured both ways on the same 737-800 and the same sample sheet:

| | One long question | Narrow questions |
|---|---|---|
| Directives that may apply | 137, of which 23 *trust* | **232, of which 92 *trust*** |
| Planted missing directives caught | 2 of 6 | **5 of 6** |
| Planted replaced and wrong-model directives caught | 7 of 7 | 7 of 7 |
| Requests, time, cost (report + audit) | 9, 27 min, $0.36 | 30, 61 min, $0.98 |

Narrow questions cost more and take longer, and they are what the app uses. The benchmark tests above were run with one question per request, as published. The saved fleet check in the demo caught 4 of its 6 planted missing directives; runs vary, and we show the run we saved rather than the best one.

### It works on a second fleet

The same code, pointed at the Airbus A320 family, read 723 directives (about 1.0M tokens) in each request for an A320-214 with CFM56-5 engines on 18 December 2026. [Open the check](https://tryinforce.vercel.app/a320).

<p align="center"><img src="docs/img/screens/a320.png" alt="The A320 check: AD 2025-24-51, the emergency flight-computer directive, listed in all three runs and invisible to a 128K search" width="900"></p>

- **It lists the emergency one.** AD 2025-24-51 orders a flight-control computer (ELAC) replaced or modified after an A320 pitched down without being commanded to. All three runs list it. A 128K search for this aircraft shows 88 of the 723 directives, and this is not one of them.
- **Most of the answer is out of a search's reach.** 456 of 563 answers depend on a directive that search would not show.
- **374 directives may apply:** 196 *trust*, 91 *check*, 87 *doubt*. Code found 86% of the quotes word for word, fewer than on the 737 checks.

**The first try fell short, and we asked again.** One question covered every airframe directive from 2017 to 2026, and its three runs listed only 22, 44 and 16. We asked that period again as five shorter date ranges, three runs each, over the same whole history. Of the 203 directives since 2017 whose text mentions the -214, 119 are now listed, 66 were replaced by a later one, and 18 are neither, so some may be missed. The check uses 30 saved requests and cost $0.74 ([split_a320.py](split_a320.py), [feature_a320.py](feature_a320.py)).

### Two outside reviews found the same mistake

We asked people to mark findings from the saved 737-800 audit on the [review page](https://tryinforce.vercel.app/review). Two sets of marks came back, on the same ten findings. One was made by a person, who did not state a background. The other was made by Claude at a reviewer's request, checking against the Federal Register text. Neither is the judgement of a licensed mechanic, and ten findings are too few to give a rate.

| Reviewer | Right | Wrong | Not sure |
|---|---|---|---|
| A person | 6 | 2 | 2 |
| Claude (AI) | 6 | 1 | 3 |

- **Both caught the same mistake, and we confirmed it in the FAA text.** InForce said AD 2001-22-11 does not apply to the 737-800, in all three runs, so it was labelled *trust*. The directive covers the 737-600, -700 and -800. Code had failed to find the model's quote in that directive, but the label did not reflect it.
- **We changed the rule because of it.** An answer whose quote code cannot find is now labelled *check* at best, even if all three runs agree. That moved 10 answers across the three saved checks, this one included.
- **They differ on one finding, AD 2015-18-04.** The person marked it wrong, saying AD 2018-10-11 replaced it. The FAA text does not support that: 2018-10-11 replaced 2018-09-10, about fan blades. Both noted, correctly, that it applies only to parts with certain serial numbers.
- **The "not sure" marks are fair.** Those directives depend on line numbers, part serial numbers or service bulletins that InForce was not given.

## Design

The interface is built for someone who has to decide, not browse. Four principles shaped it:

- **The answer first, the evidence one click away.** Each check opens on a sentence that is the finding ("115 directives may apply. 118 of 155 answers depend on a directive a 128K search would never have shown the model"). Every row opens the evidence without leaving the list.
- **Uncertainty is visible, not hidden.** Colour carries only meaning: green *certain*, blue *trust*, amber *check*, red *doubt*, violet *invisible to search*. The same five colours appear in the app, the drawings above, the CSV export and the print view.
- **No endless scrolling.** Long lists are tabbed, filtered and paged 25 at a time. The tabs stick under the header, and ↑ ↓ step through evidence.
- **One visual language from the front door to the data.** The landing page and the app share the logo, the type (Instrument Serif for headings, Inter for text), the dark liquid-glass surfaces and white pill buttons. Moving between them is a cross-document view transition, with the logo carried across.

| Token | Value |
|---|---|
| Background | `#0a0608`, with a deep blue gradient from `#010A17` |
| certain / trust / check / doubt / invisible | `#86e3ad` / `#a8c8ff` / `#f5c879` / `#ff9d92` / `#cdb0ff` |
| Headings | Instrument Serif |
| Body | Inter |
| Surfaces | translucent "liquid glass" with a 1px light edge |

The landing page is a small React, Vite and Tailwind project in [`landing/`](landing). The app is one HTML file, [`app/index.html`](app/index.html), with no build step, so it can be read and changed by anyone.

## What this is not

InForce is a checking aid for a qualified person. It does not replace one. Savant still misses about a quarter of the hidden links in our test. Some answers depend on configuration, service bulletins or line numbers that the directives alone cannot settle; the app lists those under *Check first*. Every answer carries the FAA text it rests on, so it can be verified, and it should be. We would rather this tool make a careful person faster than make a hurried person confident.

## Try it

**Without a key.** Serve the `site/` folder from any static host. It opens on the landing page, and from there:

1. **Southwest replay.** The 737-300 on 18 June 2006, described above.
2. **Today's fleet.** A 737-800 with CFM56-7B engines, with an audit of a 174-row status sheet carrying 13 planted gaps.
3. Click any row to see why it applies, the FAA's own words checked word for word, why a short-context tool would miss it, and the family of earlier and later directives it belongs to.

**With a key.** You need Python 3.11 or newer. The app itself needs nothing installed.

    python app/server.py                    # then open http://127.0.0.1:8737

Set `SUBQ_API_KEY` in your environment to read new aircraft. Without it, saved checks still open, and new requests are refused with a plain message. Never put the key in a file here. On a 737-800, a full report reads 1.29M tokens per request over 15 cached requests, taking about 34 minutes and costing $0.40. A follow-up question costs under 2 cents.

To build the landing page, use Node 18 or newer: `cd landing && npm install && npm run build`. The server then shows it at `/` and the app at `/app`. Without the build, `/` opens the app directly.

**Links you can share.** Each page has its own address: `/app`, `/southwest`, `/audit`, `/a320`, `/why` and `/mywork`. A check you ran yourself opens at `/app?run={id}`. Add `&ov=time`, `ctx` or `air` for an overview view; `&tab=audit` (or `force`, `links`, `watch`, `ask`) for a tab; `&ad={AD number}` for that directive's evidence; or `&sheet=report` for the report.

**Your own work, kept in your browser.** Open any row and mark it right, wrong or not sure, star it, or write a note. With "move to the next one" on, reviewing a check is a run of single taps. *My work* lists the checks you opened and adds your marks up by InForce's label, so you can see for yourself whether *trust* is right more often than *doubt*. Nothing leaves the browser: export it as a file to keep or move it, import it elsewhere, or download your marks as a CSV. We chose this over accounts on purpose. The hosted demo has no server, and a records tool that sends nothing anywhere is easier to trust.

**On a phone.** The top menu becomes a floating bar at the bottom: Checks, Story, Proof, My work and New. The open one shows its name next to its icon. The wide maps scroll sideways instead of shrinking.

<p align="center"><img src="docs/img/screens/phone.png" alt="The Southwest replay on a phone, with the floating menu at the bottom" width="340"></p>

## Repository map

| Path | What it is |
|---|---|
| [app/server.py](app/server.py) | The app's server: builds requests, calls Savant, checks, votes, audits, serves the API and pages |
| [app/index.html](app/index.html) | The whole app in one file: checks, evidence, audit, links, what changed, ask, export |
| [app/runs/](app/runs) | Saved checks; `demo-*.json` are the published ones |
| [landing/](landing) | The landing page (React, Vite, Tailwind) |
| [site/](site) | The static copy, built by `build_static.py` |
| [fetch.py](fetch.py), [fetch_engines.py](fetch_engines.py) | Download the 737 airframe and engine directives from the Federal Register |
| [fetch_a320.py](fetch_a320.py) | The same for the A320 family and its engines (CFM56-5, V2500, LEAP-1A, PW1100G) |
| [build.py](build.py) | Clean the directives, build the benchmark corpus with every stated link removed, and the answer key |
| [search.py](search.py) | Plain BM25 search, the baseline, and the 128K window used for *invisible to search* |
| [aircraft.py](aircraft.py), [contest.py](contest.py), [contest_score.py](contest_score.py) | The five-aircraft link test and its pre-registered rule |
| [tough.py](tough.py) | The stronger rival: summarise each directive, then compare |
| [audit.py](audit.py) | The records audit test with planted gaps |
| [proof.py](proof.py), [bench.py](bench.py) | The measured facts and the benchmark summary, from saved answers |
| [run.py](run.py), [score.py](score.py), [check.py](check.py) | The first test, its scoring, and a second-pass check |
| [docs/draw.py](docs/draw.py) | Draws the illustrations in this README, from the saved runs |
| [tests/](tests) | Tests of everything code is responsible for |
| [BENCHMARK.md](BENCHMARK.md), [EXPLAINER.md](EXPLAINER.md) | The full test record, and a plain-language explanation |

## Checking our work

    python -m unittest discover tests        # 41 tests of everything code is responsible for, no key needed
    python build_static.py                   # rebuilds the no-key demo in site/ (landing page + app + saved runs)
    python docs/draw.py                      # redraws the illustrations from the saved runs

Every model answer behind the numbers above is saved in this repository. We would welcome anyone who finds an error in them, or in our reasoning.

## Data

FAA airworthiness directives come from the Federal Register (public domain) and are downloaded by `fetch.py`, `fetch_engines.py` and `fetch_a320.py`. `app/server.py` reads the full text. The benchmark (`build.py`) uses a copy with every stated link removed. The news account of the 2006–07 case is from the Associated Press (March 2008); the AD number is our match, not theirs.
