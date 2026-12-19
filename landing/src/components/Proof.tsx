import Reveal from './Reveal'
import type { Numbers } from '../useData'

export default function Proof({ n }: { n: Numbers }) {
  const max = Math.max(...n.bench.map((b) => b.f1))
  const facts = [
    { big: `${n.replay.hidden} of ${n.replay.total}`, label: 'answers a 128K search could not give', body: `On the Southwest replay, a normal search shows the model ${n.replay.window} of ${n.replay.held} directives. Most answers rest on one it never sees.` },
    { big: `${n.searchSeesBoth[0]} of ${n.searchSeesBoth[1]}`, label: 'true links visible to search', body: 'With no AI involved, the best 128K of search results holds both ends of a real link this rarely.' },
    { big: `${n.farApart[0]} of ${n.farApart[1]}`, label: 'links span more than 128K tokens', body: 'The two directives sit too far apart for a short window to hold them together.' },
  ]
  return (
    <section id="proof" className="relative bg-[#0a0608] px-6 md:px-12 pb-24 md:pb-36">
      <div className="mx-auto max-w-6xl border-t border-white/10 pt-24 md:pt-32">
        <Reveal>
          <p className="text-white/50 text-xs tracking-[0.2em] uppercase">What breaks when it is split</p>
          <h2 className="font-instrument text-white text-4xl md:text-6xl leading-[1] tracking-tight mt-4 max-w-3xl">The answer is spread across thirty years of paper.</h2>
        </Reveal>
        <div className="mt-14 grid gap-5 md:grid-cols-3">
          {facts.map((f, i) => (
            <Reveal key={f.label} delay={i * 120}>
              <div className="liquid-glass rounded-3xl p-8 h-full">
                <div className="font-instrument text-white text-5xl md:text-6xl leading-none text-glow">{f.big}</div>
                <h3 className="text-white text-base font-medium mt-5">{f.label}</h3>
                <p className="text-white/60 text-sm leading-relaxed mt-2">{f.body}</p>
              </div>
            </Reveal>
          ))}
        </div>

        <Reveal className="mt-16 grid gap-10 md:grid-cols-[1fr_1.1fr] items-center">
          <div>
            <h3 className="font-instrument text-white text-3xl md:text-4xl leading-tight">Same model, same directives, three ways to read them.</h3>
            <p className="text-white/60 text-sm leading-relaxed mt-4 max-w-md">
              Score: links between directives found (F1), 5 aircraft, 3 runs each. A carefully built summarise-and-compare pipeline comes within two points,
              at several times the cost and hundreds of calls. We report it as measured.
            </p>
          </div>
          <div className="liquid-glass rounded-3xl p-8 space-y-5" role="img" aria-label={n.bench.map((b) => `${b.name} ${b.f1} percent`).join(', ')}>
            {n.bench.map((b) => (
              <div key={b.name}>
                <div className="flex justify-between text-sm">
                  <span className="text-white">{b.name}</span>
                  <span className="text-white font-medium tabular-nums">{b.f1}%</span>
                </div>
                <div className="mt-2 h-2 rounded-full bg-white/10 overflow-hidden">
                  <div className={`h-full rounded-full ${b.name.startsWith('Savant') ? 'bg-white button-glow' : 'bg-white/35'}`} style={{ width: `${(100 * b.f1) / max}%` }} />
                </div>
                <p className="text-white/45 text-xs mt-1.5">{b.how} &middot; ${b.usd} per answer</p>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  )
}
