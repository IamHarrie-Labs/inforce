import { useEffect, useRef } from 'react'

const RAINBOW = 'https://d2ol7oe51mr4n9.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/caa0e5b2-1173-44f0-bee6-0dff974a7166.png'
const CLOUD = 'https://d2ol7oe51mr4n9.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/fcbe7f25-3d52-45f6-8066-d74e7aa36cee.png'

const clamp = (min: number, max: number, v: number) => Math.min(max, Math.max(min, v))
const lerp = (current: number, target: number, factor: number) => current + (target - current) * factor

export default function QuoteSection() {
  const section = useRef<HTMLElement>(null)
  const rainbow = useRef<HTMLImageElement>(null)
  const left = useRef<HTMLImageElement>(null)
  const right = useRef<HTMLImageElement>(null)

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const cur = { rainbowY: 120, cloudX: 200, cloudY: 0 }
    let frame = 0

    const tick = () => {
      const el = section.current
      if (el) {
        const rect = el.getBoundingClientRect()
        const wh = window.innerHeight
        const progress = clamp(0, 1, (wh - rect.top) / (wh + rect.height))

        const inView = progress > 0.12 && progress < 0.92
        const target = { rainbowY: 120 - progress * 280, cloudX: inView ? 0 : 200, cloudY: progress * -50 }

        if (reduce) Object.assign(cur, target)
        cur.rainbowY = lerp(cur.rainbowY, target.rainbowY, 0.06)
        cur.cloudX = lerp(cur.cloudX, target.cloudX, 0.04)
        cur.cloudY = lerp(cur.cloudY, target.cloudY, 0.04)

        const opacity = clamp(0, 1, 1 - cur.cloudX / 200)
        if (rainbow.current) rainbow.current.style.transform = `translate3d(0, ${cur.rainbowY}px, 0)`
        if (left.current) {
          left.current.style.transform = `translate3d(${-cur.cloudX}px, ${cur.cloudY}px, 0)`
          left.current.style.opacity = String(opacity)
        }
        if (right.current) {
          right.current.style.transform = `translate3d(${cur.cloudX}px, ${cur.cloudY}px, 0) scaleX(-1)`
          right.current.style.opacity = String(opacity)
        }
      }
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  return (
    <section
      id="about"
      ref={section}
      className="relative h-screen w-full overflow-hidden flex items-center justify-center px-6"
      style={{ background: 'linear-gradient(to bottom, #010A17 0%, #0A4267 30%, #20658E 60%, #6BADC4 100%)' }}
    >
      <img
        ref={rainbow}
        src={RAINBOW}
        alt=""
        aria-hidden="true"
        className="absolute inset-x-0 top-0 z-30 w-full pointer-events-none will-change-transform"
        style={{ transform: 'translate3d(0, 120px, 0)' }}
      />

      <img
        ref={left}
        src={CLOUD}
        alt=""
        aria-hidden="true"
        className="hidden sm:block absolute left-0 bottom-[10%] z-10 w-[500px] md:w-[650px] pointer-events-none will-change-transform"
        style={{ marginLeft: '-50%', opacity: 0, transform: 'translate3d(-200px, 0, 0)' }}
      />
      <img
        ref={right}
        src={CLOUD}
        alt=""
        aria-hidden="true"
        className="hidden sm:block absolute right-0 bottom-[15%] z-10 w-[500px] md:w-[650px] pointer-events-none will-change-transform"
        style={{ marginRight: '-75%', opacity: 0, transform: 'translate3d(200px, 0, 0) scaleX(-1)' }}
      />

      <div className="relative z-20 max-w-4xl text-center">
        <blockquote className="font-instrument text-white text-xl sm:text-2xl md:text-4xl lg:text-[42px] leading-[1.45] md:leading-[1.5]">
          &ldquo;InForce was built on a simple belief: nobody responsible for an aircraft should have to guess whether a rule still
          applies. We read every directive the FAA has issued for the 737 or the A320 family in a single pass, check each quote against the source, and
          say plainly how sure we are. No guessing, no gaps, just the directives that are in force today.&rdquo;
        </blockquote>
        <p className="mt-6 md:mt-8 text-white/80 text-sm md:text-base tracking-wide">The InForce team</p>
      </div>
    </section>
  )
}
