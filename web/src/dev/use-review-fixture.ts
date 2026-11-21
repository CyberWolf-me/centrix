// Development only: feeds the review canvas from src/dev/review-fixture.ts instead of the
// server's stream, through the same reducer. The run's events are released one step ahead of
// the player (as a live run would report them); a decision plays the action's events on the
// server's own timing. The texts follow the screen's language, as a run's texts would.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { EMPTY, type Feed, reduce } from '@/components/canvas/model'
import type { Lang } from '@/lib/api'
import type { Category } from '@/lib/money'

type Fixture = typeof import('./review-fixture')

interface Played {
  type: 'approve' | 'decline' | 'undo'
  proposalId: number
  actionId: number
  /** How many of its events have arrived. */
  released: number
}

export interface ReviewFixture {
  ready: boolean
  feed: Feed
  categories: Category[]
  /** How many of the run's events have arrived. */
  released: number
  /** Lets the next step of the run arrive. */
  pump: () => void
  approve: (proposalId: number) => { action: { id: number; undo_until: string | null } }
  decline: (proposalId: number) => void
  undo: (actionId: number) => void
}

export function useReviewFixture(on: boolean, lang: Lang): ReviewFixture {
  const [fixture, setFixture] = useState<Fixture | null>(null)
  const [released, setReleased] = useState(0)
  const [played, setPlayed] = useState<Played[]>([])
  const timers = useRef<number[]>([])
  const count = useRef(0)

  useEffect(() => {
    if (!import.meta.env.DEV || !on) return
    let alive = true
    void import('./review-fixture').then((module) => {
      if (alive) setFixture(module)
    })
    return () => {
      alive = false
    }
  }, [on])
  useEffect(
    () => () => {
      for (const timer of timers.current) window.clearTimeout(timer)
    },
    [],
  )

  const pump = useCallback(() => {
    if (!fixture) return
    const events = fixture.reviewEvents('en')
    setReleased((n) => {
      let next = n
      while (next < events.length) {
        next++
        if (events[next - 1].type === 'run.activity') break
      }
      // The run's last lines come with its end.
      if (events.slice(next).every((event) => event.type !== 'run.activity')) next = events.length
      return next
    })
  }, [fixture])

  const { feed, applied } = useMemo(() => {
    if (!fixture) return { feed: EMPTY, applied: [] as number[] }
    let state: Feed = { ...EMPTY, accounts: fixture.accounts(lang, []) }
    for (const event of fixture.reviewEvents(lang).slice(0, released)) state = reduce(state, event)
    const done: number[] = []
    played.forEach((op, index) => {
      const events = fixture.script(op, lang, done, 100_000 + index * 100)
      for (const item of events.slice(0, op.released)) state = reduce(state, item.event)
      if (op.type === 'approve' && op.released >= events.length) done.push(op.proposalId)
      if (op.type === 'undo' && done.includes(op.proposalId)) done.splice(done.indexOf(op.proposalId), 1)
    })
    return { feed: state, applied: done }
  }, [fixture, lang, released, played])

  const play = (op: Omit<Played, 'released'>) => {
    if (!fixture) return
    const index = count.current++
    setPlayed((list) => [...list, { ...op, released: 0 }])
    fixture.script(op, 'en', applied, 0).forEach((item, k) => {
      const arrive = () => setPlayed((list) => list.map((p, i) => (i === index ? { ...p, released: Math.max(p.released, k + 1) } : p)))
      timers.current.push(window.setTimeout(arrive, item.at))
    })
  }

  return {
    ready: fixture !== null,
    feed,
    categories: useMemo(() => fixture?.categories(lang) ?? [], [fixture, lang]),
    released,
    pump,
    approve: (proposalId) => {
      const actionId = 500 + count.current
      play({ type: 'approve', proposalId, actionId })
      const undoable = fixture?.undoable(proposalId) ?? false
      return { action: { id: actionId, undo_until: undoable ? new Date(Date.now() + 15 * 60_000).toISOString() : null } }
    },
    decline: (proposalId) => play({ type: 'decline', proposalId, actionId: 0 }),
    undo: (actionId) => {
      const proposalId = feed.actions.find((a) => a.id === actionId)?.proposal_id
      if (proposalId != null) play({ type: 'undo', proposalId, actionId })
    },
  }
}
