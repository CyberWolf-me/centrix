// The research screen's model. The server's events are the facts (what Centrix did, in order);
// the player decides when the viewer sees each one: every step stays on screen long enough to
// read, nothing is shown before it happened, and a long backlog plays faster so the screen
// never lags far behind the real run. Nothing here invents a step.

import { useEffect, useRef, useState } from 'react'
import type { ActivityDetail, CalcFigure, RunStep, ServerEvent, StatFigure } from '@/lib/events'

export interface Act extends ActivityDetail {
  id: number
  kind: 'search' | 'read' | 'calc' | 'write' | 'note'
  text: string
  url: string | null
  topic?: 'site'
  step: string | null
}

export interface Saved {
  id: number
  section: string
  checked: number
}

export interface RunState {
  runId: number | null
  mode: 'ai' | 'example' | null
  replay: boolean
  /** The language the run's own lines are written in (the screen may be in another). */
  lang: 'uz' | 'ru' | 'en' | null
  steps: RunStep[]
  step: string | null
  acts: Act[]
  saved: Saved[]
  rejected: number
  status: 'idle' | 'running' | 'done' | 'failed' | 'stopped'
  /** How long the run took on the server, once it has finished. */
  seconds: number | null
}

export const EMPTY: RunState = {
  runId: null,
  mode: null,
  replay: false,
  lang: null,
  steps: [],
  step: null,
  acts: [],
  saved: [],
  rejected: 0,
  status: 'idle',
  seconds: null,
}

export const STEP_ORDER = ['read', 'market', 'write', 'check']

export function reduce(state: RunState, event: ServerEvent): RunState {
  switch (event.type) {
    case 'run.started':
      if (event.data.kind !== 'plan') return state
      return {
        ...EMPTY,
        runId: event.data.run_id,
        mode: event.data.mode,
        replay: Boolean(event.data.replay),
        lang: event.data.lang ?? null,
        steps: event.data.steps,
        status: 'running',
      }
    case 'run.step':
      return event.data.run_id === state.runId ? { ...state, step: event.data.step } : state
    case 'run.activity': {
      if (event.data.run_id !== state.runId) return state
      const { run_id: _, ...data } = event.data
      return { ...state, acts: [...state.acts, { ...data, id: event.id, step: state.step }] }
    }
    case 'plan.section_saved':
      if (state.status !== 'running') return state
      return { ...state, saved: [...state.saved, { id: event.id, section: event.data.section, checked: event.data.checked }] }
    case 'plan.section_rejected':
      return state.status === 'running' ? { ...state, rejected: state.rejected + 1 } : state
    case 'run.finished':
      return event.data.run_id === state.runId
        ? { ...state, status: event.data.status, seconds: event.data.seconds ?? null }
        : state
    default:
      return state
  }
}

export function host(url: string | null | undefined): string {
  if (!url) return ''
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

/** "Qidiryapman: kafe ijarasi (olx.uz)" -> "kafe ijarasi (olx.uz)". */
export function afterColon(text: string): string {
  const at = text.indexOf(': ')
  return at > -1 && at < 40 ? text.slice(at + 2) : text
}

// ---------------------------------------------------------------- beats

export type BeatType =
  | 'site' // what the map shows around the spot
  | 'search' // a query sent
  | 'results' // what the search found
  | 'open' // a page being opened
  | 'page' // a page read
  | 'stat' // an official figure from stat.uz
  | 'failed' // a page or search that did not work
  | 'fact' // a figure taken from a page
  | 'calc' // a calculator
  | 'write' // a section being written
  | 'saved' // a section saved and checked
  | 'note' // Centrix's own words

export interface Beat {
  key: string
  type: BeatType
  act?: Act
  saved?: Saved
  step: string | null
}

function isStat(act: Act): boolean {
  if (act.source === 'stat') return true
  const name = host(act.url)
  return act.kind === 'read' && (name === 'stat.uz' || name.endsWith('.stat.uz'))
}

export function beatType(act: Act): BeatType {
  if (act.topic === 'site') return 'site'
  if (act.phase === 'failed') return 'failed'
  switch (act.kind) {
    case 'search':
      return act.phase === 'results' ? 'results' : 'search'
    case 'read':
      if (isStat(act)) return 'stat'
      return act.phase === 'start' ? 'open' : 'page'
    case 'calc':
      if (act.tool === 'record_fact' || act.fact || (act.url && !act.tool)) return 'fact'
      return 'calc'
    case 'write':
      return 'write'
    default:
      return 'note'
  }
}

/** The run as a list of beats, in the order the server reported them. */
export function beatsOf(run: RunState): Beat[] {
  const out: Beat[] = []
  const saved = [...run.saved]
  let s = 0
  for (const act of run.acts) {
    while (s < saved.length && saved[s].id < act.id) {
      out.push({ key: `s${saved[s].id}`, type: 'saved', saved: saved[s], step: 'write' })
      s++
    }
    // The "opening the statistics" line is only a header for the stat pages that follow.
    if (act.kind === 'calc' && act.tool === 'market_snapshot') continue
    out.push({ key: `a${act.id}`, type: beatType(act), act, step: act.step })
  }
  for (; s < saved.length; s++) out.push({ key: `s${saved[s].id}`, type: 'saved', saved: saved[s], step: 'write' })
  return out
}

/** How long a beat stays on screen at normal pace, in ms. */
export function dwell(beat: Beat, competitors = 0): number {
  switch (beat.type) {
    case 'site':
      return 3200 + Math.min(competitors, 14) * 420 + 2400
    case 'search':
      return 1900
    case 'results':
      return 2600
    case 'open':
      return 1200
    case 'page':
      return 3400
    case 'stat':
      return 2300
    case 'failed':
      return 1500
    case 'fact':
      return 3400
    case 'calc':
      return 1700
    case 'write':
      return 1000
    case 'saved':
      return 650
    case 'note': {
      const length = beat.act?.text.length ?? 0
      return Math.min(3800, 1400 + length * 22)
    }
  }
}

/** A long backlog plays faster, so the screen keeps up with the real run. */
export function pace(backlog: number): number {
  if (backlog > 24) return 0.25
  if (backlog > 12) return 0.4
  if (backlog > 6) return 0.65
  return 1
}

export const SITE_COUNT_FROM = 2600
export const SITE_COUNT_EVERY = 420

// ---------------------------------------------------------------- the player

export interface Player {
  /** Index of the beat on screen; -1 before the first. */
  index: number
  /** ms since the beat on screen appeared. */
  inBeat: number
  /** ms since the first beat appeared (frozen at the end). */
  elapsed: number
  /** Everything reported so far has been on screen for a while, and the run is still going. */
  waiting: boolean
  /** ms the screen has had nothing new to show (0 while a beat is still being shown). */
  waited: number
  /** The run is over and everything has been shown. */
  ended: boolean
  /** A finished run is opening on its end while its events still arrive. */
  opening: boolean
  restart: () => void
  skipToEnd: () => void
}

/** The longest a beat waits for Centrix to finish saying its line, in ms. */
export const HOLD_MAX = 7000
/** A pause this short between two steps is not worth a "thinking" line, in ms. */
export const WAIT_GRACE = 1200

/**
 * `hold`: Centrix is still saying the line of the beat on screen. The beat then stays until the
 * line ends (at most HOLD_MAX past its normal time), so voice and screen move together. A long
 * backlog does not wait: the screen keeps up with the run and the voice drops lines instead.
 */
export function usePlayer(
  beats: Beat[],
  status: RunState['status'],
  competitors: number,
  openAtEnd: boolean,
  hold = false,
): Player {
  const [index, setIndex] = useState(-1)
  const [since, setSince] = useState(() => Date.now())
  const [first, setFirst] = useState<number | null>(null)
  const [stopped, setStopped] = useState<number | null>(null)
  const [now, setNow] = useState(() => Date.now())
  const jumped = useRef(false)
  const [opening, setOpening] = useState(false)
  const over = status === 'done' || status === 'failed' || status === 'stopped'

  // A run that ended before the screen opened starts at its end, and stays there while the
  // rest of its events arrive (they come one by one), until "Watch again".
  useEffect(() => {
    if (!openAtEnd || !beats.length || (jumped.current && !opening)) return
    const t = Date.now()
    setIndex(beats.length - 1)
    setSince(t - 60_000)
    if (!jumped.current) {
      jumped.current = true
      setOpening(true)
      setFirst(t)
      setStopped(t)
    }
  }, [openAtEnd, beats.length, opening])

  const atEnd = index >= beats.length - 1
  const ended = over && ((atEnd && beats.length > 0 && stopped !== null) || beats.length === 0)
  useEffect(() => {
    if (ended) return
    const timer = window.setInterval(() => setNow(Date.now()), 100)
    return () => window.clearInterval(timer)
  }, [ended])

  useEffect(() => {
    if (ended) return
    const t = now
    if (index < beats.length - 1) {
      const current = index >= 0 ? beats[index] : null
      const backlog = beats.length - 1 - index
      const need = current ? dwell(current, competitors) * pace(backlog) : 400
      const held = hold && current !== null && backlog <= 6 && t - since < need + HOLD_MAX
      if (t - since >= need && !held) {
        setIndex(index + 1)
        setSince(t)
        if (first === null) setFirst(t)
      }
    } else if (
      over &&
      beats.length &&
      index >= 0 &&
      t - since >= dwell(beats[index], competitors) + 900 &&
      !(hold && t - since < dwell(beats[index], competitors) + 900 + HOLD_MAX)
    ) {
      setStopped(t)
    }
  }, [now, index, beats, since, first, over, competitors, ended, hold])

  const t = stopped ?? now
  const waited =
    !over && index >= beats.length - 1 && index >= 0 ? Math.max(0, now - since - (beats[index] ? dwell(beats[index], competitors) : 0)) : 0
  return {
    index,
    inBeat: Math.max(0, t - since),
    elapsed: first === null ? 0 : Math.max(0, t - first),
    waiting: waited > WAIT_GRACE,
    waited,
    ended,
    opening: opening && !ended,
    restart: () => {
      const t0 = Date.now()
      setOpening(false)
      setIndex(-1)
      setSince(t0)
      setFirst(null)
      setStopped(null)
      setNow(t0)
    },
    skipToEnd: () => {
      const t0 = Date.now()
      setIndex(beats.length - 1)
      setSince(t0 - 60_000)
      setStopped(over ? t0 : null)
    },
  }
}

// ---------------------------------------------------------------- what is on screen

export type WindowId = 'map' | 'browser' | 'console' | 'findings' | 'plan'

export function windowOf(type: BeatType): WindowId | null {
  switch (type) {
    case 'site':
      return 'map'
    case 'search':
    case 'results':
    case 'open':
    case 'page':
    case 'stat':
    case 'failed':
    case 'fact':
      return 'browser'
    case 'calc':
      return 'findings'
    case 'write':
    case 'saved':
      return 'plan'
    default:
      return null
  }
}

export type Finding =
  | { key: string; kind: 'site'; figure: CalcFigure }
  | { key: string; kind: 'stat'; figure: StatFigure; url: string | null }
  | { key: string; kind: 'fact'; act: Act }
  | { key: string; kind: 'calc'; figure: CalcFigure; tool: string }

function isStatFigure(f: CalcFigure | StatFigure): f is StatFigure {
  return 'label' in f
}

/** The findings board after `shown` beats: newest first, a calculator figure replaced by its newer value. */
export function findings(beats: Beat[], shown: number): Finding[] {
  const out = new Map<string, Finding>()
  for (const beat of beats.slice(0, shown)) {
    const act = beat.act
    if (!act) continue
    if (beat.type === 'site') {
      for (const f of act.figures ?? []) if (!isStatFigure(f)) out.set(`site-${f.key}`, { key: `site-${f.key}`, kind: 'site', figure: f })
    } else if (beat.type === 'stat') {
      for (const f of act.figures ?? []) {
        if (isStatFigure(f)) out.set(`stat-${f.label}`, { key: `stat-${f.label}`, kind: 'stat', figure: f, url: act.url })
      }
    } else if (beat.type === 'fact') {
      out.set(`fact-${act.id}`, { key: `fact-${act.id}`, kind: 'fact', act })
    } else if (beat.type === 'calc') {
      for (const f of act.figures ?? []) {
        if (!isStatFigure(f)) out.set(`calc-${f.key}`, { key: `calc-${f.key}`, kind: 'calc', figure: f, tool: act.tool ?? '' })
      }
    }
  }
  return [...out.values()].reverse()
}
