import { useEffect, useState } from 'react'
import Button from './Button'
import { APP, FLEET, REPLAY } from '../links'

const VIDEO =
  'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260613_180732_a54afbf6-b30d-470e-861f-669871f09f67.mp4'

const LINKS = [
  { label: 'About', href: '#about' },
  { label: 'Southwest replay', href: REPLAY },
  { label: 'Fleet audit', href: FLEET },
  { label: 'Demo', href: APP },
]

const EASE = 'cubic-bezier(0.22,1,0.36,1)'

export default function Hero() {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : ''
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const line = 'block h-[2px] w-6 bg-white rounded-full'

  return (
    <section className="relative h-screen w-full overflow-hidden">
      <video className="absolute inset-0 h-full w-full object-cover" src={VIDEO} autoPlay muted loop playsInline aria-hidden="true" />
      <div className="absolute inset-0 bg-black/20" />

      {/* Navbar */}
      <nav className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between px-6 md:px-12 py-5" aria-label="Main">
        <a href="#" aria-label="InForce home" className="relative z-50">
          <img src="./inforce-horizontal-white.png" alt="InForce" className="brand-logo h-5 md:h-6 w-auto" />
        </a>

        <div className="hidden md:flex items-center gap-12">
          {LINKS.map((l) => (
            <a key={l.label} href={l.href} className="text-white/80 hover:text-white text-sm tracking-wide transition-colors">
              {l.label}
            </a>
          ))}
        </div>

        <div className="hidden md:block">
          <Button href={APP}>Open the demo</Button>
        </div>

        {/* Mobile hamburger */}
        <button
          className="md:hidden relative z-50 flex h-10 w-10 flex-col items-center justify-center gap-[7px]"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
        >
          <span className={line} style={{ transition: `transform 400ms ${EASE}`, transform: open ? 'translateY(9px) rotate(45deg)' : 'none' }} />
          <span className={line} style={{ transition: `opacity 300ms ${EASE}, transform 300ms ${EASE}`, opacity: open ? 0 : 1, transform: open ? 'scaleX(0)' : 'none' }} />
          <span className={line} style={{ transition: `transform 400ms ${EASE}`, transform: open ? 'translateY(-9px) rotate(-45deg)' : 'none' }} />
        </button>
      </nav>

      {/* Mobile menu */}
      <div
        className={`md:hidden fixed inset-0 z-40 bg-black/40 transition-opacity duration-500 ${open ? 'opacity-100' : 'pointer-events-none opacity-0'}`}
        onClick={() => setOpen(false)}
      />
      <aside
        className="md:hidden fixed top-0 right-0 z-40 flex h-full w-[85%] max-w-[340px] flex-col bg-[#0a0608]/95 backdrop-blur-xl border-l border-white/10 px-8 pt-24 pb-10"
        style={{ transition: `transform 500ms ${EASE}`, transform: open ? 'translateX(0)' : 'translateX(100%)' }}
        aria-hidden={!open}
      >
        <div className="flex flex-col gap-7">
          {LINKS.map((l, i) => (
            <a
              key={l.label}
              href={l.href}
              tabIndex={open ? 0 : -1}
              onClick={() => setOpen(false)}
              className="text-white/80 hover:text-white text-lg tracking-wide"
              style={{
                transition: `opacity 500ms ${EASE} ${150 + i * 75}ms, transform 500ms ${EASE} ${150 + i * 75}ms`,
                opacity: open ? 1 : 0,
                transform: open ? 'translateX(0)' : 'translateX(24px)',
              }}
            >
              {l.label}
            </a>
          ))}
        </div>
        <div
          className="mt-auto"
          style={{ transition: `opacity 500ms ${EASE} 450ms, transform 500ms ${EASE} 450ms`, opacity: open ? 1 : 0, transform: open ? 'none' : 'translateX(24px)' }}
        >
          <Button href={APP} className="w-full text-center">Open the demo</Button>
        </div>
      </aside>

      {/* Center content */}
      <div className="absolute inset-0 flex flex-col items-center justify-center px-6 -mt-[120px]">
        <h1 className="font-instrument text-white text-[36px] md:text-7xl lg:text-[110px] leading-[0.9] tracking-tight text-center text-glow">
          Every directive.
          <br />
          One request.
        </h1>
        <p className="text-white/70 text-sm md:text-base text-center mt-5 md:mt-7 max-w-xl">
          Every FAA airworthiness directive for the Boeing 737 or the Airbus A320 family, read at once, with every quote checked against the FAA&rsquo;s own text.
        </p>
        <div className="mt-6 md:mt-9">
          <Button href={APP}>See what&rsquo;s in force</Button>
        </div>
      </div>

      {/* Indicator (desktop only) */}
      <div className="hidden md:flex absolute bottom-8 left-8 items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-full border border-white/20">
          <span className="block h-[2px] w-3 bg-white/70 rounded-full" />
        </div>
        <div className="text-white/60 text-xs leading-tight">
          One request
          <br />
          1.3M tokens
        </div>
      </div>
    </section>
  )
}
