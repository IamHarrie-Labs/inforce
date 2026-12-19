import { useEffect, useState } from 'react'

// Live numbers from the saved runs the demo ships with (site/data/*.json).
// The fallbacks are the same measured values, so the page reads correctly even before the data loads.
export type Numbers = {
  count: number
  bench: { name: string; f1: number; how: string; usd: number | string }[]
  searchSeesBoth: [number, number]
  farApart: [number, number]
  replay: { hidden: number; total: number; window: number; held: number; inForce: number }
  fleet: { tokens: number; usd: number; inForce: number; quotes: number }
}

const FALLBACK: Numbers = {
  count: 778,
  bench: [
    { name: 'Savant', f1: 75, how: 'every directive in one request', usd: 0.05 },
    { name: 'Summarise loop', f1: 73, how: 'one summary per directive, then compare', usd: 0.33 },
    { name: 'Search', f1: 15, how: 'best matches that fit in 128K', usd: 0.02 },
  ],
  searchSeesBoth: [24, 267],
  farApart: [67, 139],
  replay: { hidden: 118, total: 155, window: 62, held: 289, inForce: 115 },
  fleet: { tokens: 1.29, usd: 0.4, inForce: 232, quotes: 90 },
}

async function get(url: string) {
  try {
    const r = await fetch(url)
    return r.ok ? await r.json() : null
  } catch {
    return null
  }
}

export function useData(): Numbers {
  const [n, setN] = useState<Numbers>(FALLBACK)
  useEffect(() => {
    ;(async () => {
      const [info, rep, fleet] = await Promise.all([
        get('data/info.json'),
        get('data/run-demo-737-300-2006-06-18-replay.json'),
        get('data/run-demo-737-800-cfm56-7b-v2.json'),
      ])
      setN((old) => {
        const next = { ...old }
        if (info) {
          next.count = info.count ?? old.count
          if (info.bench?.arms) next.bench = info.bench.arms.map((a: any) => ({ name: a.name, f1: a.f1, how: a.how, usd: a.usd }))
          const P = info.proof || {}
          if (P.C_search_sees_both) next.searchSeesBoth = [P.C_search_sees_both.both_seen, P.C_search_sees_both.links]
          if (P.D_distance_tokens) next.farApart = [P.D_distance_tokens.over_128k, P.D_distance_tokens.links]
        }
        if (rep?.search) {
          const S = rep.search
          next.replay = { hidden: S.in_force_hidden + S.links_hidden, total: S.in_force + S.links, window: S.window, held: S.held, inForce: rep.report.in_force.length }
        }
        if (fleet) {
          const all = [...fleet.report.in_force, ...fleet.report.links]
          next.fleet = { tokens: fleet.tokens / 1e6, usd: fleet.usd, inForce: fleet.report.in_force.length, quotes: Math.round((100 * all.filter((x: any) => x.quote_ok).length) / all.length) }
        }
        return next
      })
    })()
  }, [])
  return n
}
