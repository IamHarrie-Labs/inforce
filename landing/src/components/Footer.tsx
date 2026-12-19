import { APP, FLEET, REPLAY } from '../links'

export default function Footer() {
  return (
    <footer className="bg-[#0a0608] border-t border-white/10 px-6 md:px-12 py-12">
      <div className="mx-auto max-w-6xl flex flex-col md:flex-row gap-8 md:items-center justify-between">
        <img src="./inforce-horizontal-white.png" alt="InForce" className="h-5 w-auto self-start" />
        <nav className="flex flex-wrap gap-x-8 gap-y-3 text-sm text-white/60" aria-label="Footer">
          <a className="hover:text-white" href="#how">How it works</a>
          <a className="hover:text-white" href="#proof">Proof</a>
          <a className="hover:text-white" href={REPLAY}>Southwest replay</a>
          <a className="hover:text-white" href={FLEET}>Fleet audit</a>
          <a className="hover:text-white" href={APP}>Demo</a>
        </nav>
      </div>
      <p className="mx-auto max-w-6xl mt-8 text-xs text-white/40 leading-relaxed">
        Built for SubQ&rsquo;s Contextmaxxing Competition with the Savant long-context model. A research tool, not FAA guidance: always confirm against the
        published directives before acting on an answer.
      </p>
    </footer>
  )
}
