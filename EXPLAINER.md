# InForce, explained simply

## The problem

Every plane flying in the US has to obey safety orders from the FAA, called airworthiness directives. Think of them as recall notices for aircraft: "inspect this part every 3,000 flights", "replace that wire by June".

A Boeing 737 has collected **683 of these orders since 1995**. That's about as much text as 10 long novels. And they keep rewriting each other: a 2014 order might cancel a 2002 one, or quietly change how often an inspection happens, and it doesn't always say so plainly.

Airlines keep a list for each plane of the orders they think apply, called a status sheet. If an order is **missing** from that list, nobody inspects that part. That's how planes end up grounded, or worse.

## Why this is hard for normal AI tools

Most AI tools can only read a small slice of text at a time, so they "search" for the bits that look relevant and read only those.

That works when you know what you're looking for. It fails here, because **the dangerous thing is what's missing**. You can't search for an order that isn't on the list: nothing on the list points to it. To spot the gap, you have to know every order and compare it against the list.

We measured this: the best search could put both halves of a connection between two orders in front of the AI only **9% of the time**. Half the connections link orders that sit further apart than a normal AI can read in one go.

## Our solution

SubQ's model, Savant, can read about 4 million tokens (roughly 3 million words) in one go. So InForce does the simple, powerful thing:

1. Put **all 683 orders plus the plane's status sheet** into one request.
2. Ask: what's missing, what's out of date, and what doesn't belong here?
3. Let ordinary code check everything code can prove: every quote really is in the FAA text, the dates are in the right order, and anything the FAA states outright is applied automatically.
4. Ask the same question **3 times**. The second and third times are cheap, because Savant remembers the text it just read (caching). If all 3 answers agree, we mark it **trust**. If only 1 of 3 says it, we mark it **doubt**. On our tests, "all 3 agree" was right about 9 times in 10; "only 1" was right about 1 time in 4.

So a planner doesn't have to recheck everything, just the short "check" list.

## What it costs

One full check of a plane: about 6 minutes and about 13 cents. A follow-up question: about 100 seconds and under 2 cents, because the history is already cached.

## What we're honest about

We built the strongest rival we could think of: a pipeline that summarises every order one by one (450 AI calls) and then compares the summaries. It got close to Savant on finding links between orders. We set ourselves a 10-point bar to claim victory before testing, didn't clear it, and say so. Savant's advantage is doing it in 1 call instead of 450, for a sixth of the cost, with a trust label on every answer. It is a checking tool for a qualified person, not a replacement for one.

## One-line version

**InForce reads every safety order ever issued for a Boeing 737 at once, compares them with a plane's records, finds what's missing, and tells you which findings to trust.**
