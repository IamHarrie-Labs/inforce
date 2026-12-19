import Button from './Button'
import Reveal from './Reveal'
import { FLEET, REPLAY } from '../links'
import type { Numbers } from '../useData'

export default function Replay({ n }: { n: Numbers }) {
  return (
    <section id="replay" className="relative bg-[#0a0608] px-6 md:px-12 pb-24 md:pb-36">
      <div className="mx-auto max-w-6xl grid gap-5 md:grid-cols-2">
        <Reveal>
          <a href={REPLAY} className="group liquid-glass rounded-3xl p-8 md:p-10 h-full flex flex-col" style={{ background: 'linear-gradient(160deg, rgba(10,66,103,0.55), rgba(1,10,23,0.2))' }}>
            <p className="text-white/50 text-xs tracking-[0.2em] uppercase">A real case, replayed</p>
            <h3 className="font-instrument text-white text-3xl md:text-[42px] leading-[1.1] mt-4">The day the missed inspections began.</h3>
            <p className="text-white/65 text-sm leading-relaxed mt-4">
              In 2004 the FAA required repeat fuselage crack inspections on older 737s. In 2006 and 2007 one airline flew 46 of them without
              those inspections, on nearly 60,000 flights. We asked InForce about a 737-300 on the first day.
            </p>
            <div className="mt-8 flex gap-8 text-white">
              <div><div className="font-instrument text-4xl">{n.replay.inForce}</div><div className="text-white/50 text-xs mt-1">directives in force</div></div>
              <div><div className="font-instrument text-4xl">3 of 3</div><div className="text-white/50 text-xs mt-1">runs list the 2004 directive</div></div>
              <div><div className="font-instrument text-4xl">Hidden</div><div className="text-white/50 text-xs mt-1">from a 128K search</div></div>
            </div>
            <span className="mt-auto pt-8 text-white text-sm tracking-wide group-hover:translate-x-1 transition-transform">&#9654; Play the story &rarr;</span>
          </a>
        </Reveal>
        <Reveal delay={120}>
          <a href={FLEET} className="group liquid-glass rounded-3xl p-8 md:p-10 h-full flex flex-col">
            <p className="text-white/50 text-xs tracking-[0.2em] uppercase">Today&rsquo;s fleet</p>
            <h3 className="font-instrument text-white text-3xl md:text-[42px] leading-[1.1] mt-4">Audit an aircraft&rsquo;s records.</h3>
            <p className="text-white/65 text-sm leading-relaxed mt-4">
              A 737-800 with CFM56-7B engines. Paste its status sheet and InForce flags directives that are missing, already replaced, or never applied
              to that aircraft, each with the FAA&rsquo;s own words.
            </p>
            <div className="mt-8 flex gap-8 text-white">
              <div><div className="font-instrument text-4xl">{n.fleet.inForce}</div><div className="text-white/50 text-xs mt-1">directives that may apply</div></div>
              <div><div className="font-instrument text-4xl">{n.fleet.tokens.toFixed(1)}M</div><div className="text-white/50 text-xs mt-1">tokens, one request</div></div>
              <div><div className="font-instrument text-4xl">${n.fleet.usd.toFixed(2)}</div><div className="text-white/50 text-xs mt-1">for the full report</div></div>
            </div>
            <span className="mt-auto pt-8 text-white text-sm tracking-wide group-hover:translate-x-1 transition-transform">Open the audit &rarr;</span>
          </a>
        </Reveal>
      </div>
      <Reveal className="mx-auto max-w-6xl mt-20 text-center">
        <h2 className="font-instrument text-white text-4xl md:text-6xl leading-[1] tracking-tight text-glow">See what&rsquo;s in force.</h2>
        <div className="mt-8"><Button href="app.html">Open the demo</Button></div>
      </Reveal>
    </section>
  )
}
