import Reveal from './Reveal'

const STEPS = [
  { n: '01', title: 'Everything goes in at once', body: 'Every directive the FAA has issued for the fleet, in date order, in one request: about 1.3 million tokens for the 737, 1 million for the A320 family. Nothing is cut up, so nothing falls between the pieces.' },
  { n: '02', title: 'Code proves what it can', body: 'Every quote must appear word for word in the FAA text. Replacements the FAA states are applied automatically, and findings that are provably wrong are removed.' },
  { n: '03', title: 'Every answer says how sure it is', body: 'Each question is asked three times over the cached history. Answers all runs agree on are labelled trust; the rest are marked check or doubt.' },
]

export default function HowItWorks() {
  return (
    <section id="how" className="relative bg-[#0a0608] px-6 md:px-12 py-24 md:py-36">
      <div className="mx-auto max-w-6xl">
        <Reveal>
          <p className="text-white/50 text-xs tracking-[0.2em] uppercase">How it works</p>
          <h2 className="font-instrument text-white text-4xl md:text-6xl leading-[1] tracking-tight mt-4 max-w-3xl">Code proves. The model reads.</h2>
        </Reveal>
        <div className="mt-14 grid gap-5 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <Reveal key={s.n} delay={i * 120}>
              <div className="liquid-glass rounded-3xl p-8 h-full">
                <span className="font-instrument text-white/40 text-5xl">{s.n}</span>
                <h3 className="text-white text-lg font-medium mt-6">{s.title}</h3>
                <p className="text-white/60 text-sm leading-relaxed mt-3">{s.body}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}
