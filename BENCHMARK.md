# InForce: two tests

1. **Whole aircraft** (`contest.py`): the test that decides. Described first.
2. **Single links** (`run.py`): the earlier, easier test. Described second.

Both need Python 3.11 or newer and nothing else. For live runs set `SUBQ_API_KEY` in your environment. Never put the key in a file here.

## Test 1: whole aircraft

**Question:** given a Boeing 737 model and a date, which orders may apply, and which orders replace or change each other?

Five aircraft, from a 737-200 in 2004 to a 737-800 in 2026. Three methods use the same model and the same text:

| Method | How it works |
|---|---|
| savant | Every order up to that date in one request (about 350K to 1.1M tokens) |
| search | The best matches that fit in 128K, one request |
| loop | Reads orders one at a time, writes a short card for each, then compares all the cards in one request |

    python contest.py --dry-run             # size and cost, no key
    python contest.py --cases 1             # one aircraft, about $0.26
    python contest.py --runs 3              # full test, about $2.41
    python contest_score.py                 # results and verdict

**Known without a model:** one-shot search is shown only 51 of the 214 orders that may apply to the 737-800, and 5 of its 74 links. The loop is the rival that matters.

**Rule fixed in advance.** Keep In Force only if, over five aircraft and three runs:
1. Savant's score on links (F1) beats the best rival by at least 10 points, and the 95% range for links found stays above zero.
2. Savant does not miss over 5 points more applicable orders than that rival.

**Tougher rivals (`tough.py`).** The loop's 100-word cards leave much of its 128K unused on smaller aircraft, so two stronger methods were added on 15 December, after seeing one aircraft's results but before running either of them:

| Method | How it works |
|---|---|
| longcards | The loop, with cards as long as 128K allows (348 words for the smallest aircraft, 102 for the largest) |
| pairs | No summaries. Each order is read in full beside its closest earlier orders, about 50K tokens. Code joins the answers. The older order is in view for 135 of 139 true links |

    python tough.py --dry-run
    python tough.py --cases 1               # one aircraft, about $1.46
    python tough.py                         # all five, about $6.82
    python contest_score.py data/aircraft_answers.jsonl data/tough_answers.jsonl

The same two rules apply, now against the best of all four rivals. These two are run once each, while Savant's answers are a majority of three runs, which slightly favours Savant.

**Scoring change, made after seeing results.** On the 737-300, Savant found the right pairs but swapped the "newer" and "older" boxes on most of them. The dates already say which order is newer, so the scorer now also reports a version that sets direction by date, for every method. The strict version is still printed first. If the two give different verdicts, say so.

**Test 3: records audit (`audit.py`).** An aircraft's AD status sheet is built from the answer key, then 26 known gaps are planted per aircraft: 10 applicable orders left off, 8 replaced orders still tracked, 8 orders for other aircraft. Same three methods. The pass rule was written into `audit.py` on 17 December before any model saw a sheet: Savant must beat the best rival's F1 on findings by 10 points with the 95% range of its lead above zero, and must not flag correct rows more than 5 points more often. Results: **no clear advantage**, by our own rule.

| Method | Gaps caught (of 130) | Precision | F1 | Missing ADs found (of 50) | Replaced ADs (of 40) | Wrong-model ADs (of 40) | Correct rows wrongly flagged | Cost per answer |
|---|---|---|---|---|---|---|---|---|
| **Savant, one request** | **103** | 66% | **72%** | **36** | **28** | **39** | 3.4% | $0.04 |
| Summarise each directive, then compare | 93 | 67% | 69% | 31 | 25 | 37 | 2.7% | $0.33 |
| Search, best 128K | 31 | 61% | 34% | 19 | 5 | 7 | 0.3% | $0.01 |

Majority of 3 runs, 5 aircraft. Savant led the pipeline by 3 points of F1 (rule: 10) and caught 10 more gaps; the 95% range of its lead in gaps caught is +1 to +15 points, so it is ahead, but not by the margin we set. Search fails outright: it found 5 of 40 replaced ADs.

**After the fact (not part of the rule):** findings Savant gave in all 3 runs were right 79% of the time (79/100), in 2 runs 43% (24/56), in 1 run 8% (9/112). This is why the app labels findings trust, check and doubt.

**Final result (17 December).** With checked cards, over 5 aircraft and 3 runs: Savant link F1 75%, loop 73%, search 15%. Savant's lead is 2 points (95% range -8 to +2), short of the 10 required. Verdict: drop In Force for the contest. The tougher check was stopped, since it could not change this.

**Self-check pass (`check.py`, tried after the test).** Savant re-read its cached orders, checked its first answer and quoted evidence for each link. Link F1 went from 75% to 73%, so the app does not use it. Useful finding: 210 of 213 quotes it gave appear word for word in the FAA text, so the app shows code-checked quotes.

**Retracted result.** On 16 December the test printed "keep In Force" (Savant 75%, loop 56%). That is void: 106 of the loop's 683 cards were only a title, such as "AD summary", because nothing checked them. Among links where both cards were real, the loop matched Savant. Cards under 40 words are now rejected and asked for again, and the loop is being rerun. The old files are in `data/invalid/`.

**Answer key:** 139 different links stated by the FAA, plus which orders name each model. I read about 50 applicability paragraphs while checking it and fixed three parsing faults.

**What this test does not show**
- The FAA's statements about replaced orders are hidden, to test whether links can be worked out. In a real product, code would read the stated ones directly. A win here shows skill at finding *unstated* links, not that a finished product needs Savant.
- "May apply" ignores serial numbers and installed parts.
- It does not test deadlines, approved alternative methods or which individual duties survive.
- An order replaced by one we do not hold still counts as in force.
- 13 orders with unclear applicability are left out of the scoring.
- A model with a 1M-token window could hold four of the five cases.

## Test 2: single links

**Question:** does reading every Boeing 737 safety order at once find links between orders better than ordinary search with the same model?

**Data:** 683 FAA airworthiness directives, 1995 to 2026, from the Federal Register. After trimming and masking they come to about 1.12M tokens.

**Answer key:** the FAA's own statements that one directive replaces another, or ends a duty in it. Those sentences and all reference numbers are removed before any model sees the text. There are 76 test directives: 30 that replace an older one, 26 that only affect one, and 20 controls that name none.

### Result so far (no model used)

One 128K search request already contains the correct older directive for **65 of 67 links (97%)**. Reading everything can therefore add very little by *seeing* more. Savant can only win if the same model recognises links better with the full set in view.

### Run it

    python run.py --dry-run     # size and cost, no key
    python run.py --limit 6     # small first run
    python run.py               # every target, both methods
    python score.py             # results and verdict

`fetch.py`, `build.py` and `search.py` rebuild the data and the search numbers above.

### Rule fixed in advance

Drop the idea if either is true:
1. Savant's recall leads search by less than 25 points.
2. Fewer than half of the extra links Savant reports are real, checked by hand in `data/extras_to_check.csv`.

### Limits

- Labels come from wording rules. I read the sentences behind a first version, found about 8 wrong out of 44, and tightened the rules. The new set has not been fully re-read.
- A link the FAA never stated counts as wrong until someone checks it.
- 16 correction notices, 5 documents that could not be parsed, 2 duplicates and 1 with no plain text are left out.
- Research only. Never use this to decide whether an aircraft may fly.
