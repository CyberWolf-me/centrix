// The review canvas's model. The server's events are the facts (what Centrix did to the statement,
// what it read, counted and proposed, in order). The reducer keeps them; the player decides when
// the viewer sees each step, lane by lane, so work that does not wait for other work is seen
// side by side; `reviewAt` says what is on screen then. Nothing here invents a step.

import { useEffect, useMemo, useRef, useState } from 'react'
import type { Beat as BrowserBeat } from '@/components/run/model'
import type {
  ActionStart,
  LabelledFigure,
  OfferFact,
  RecurringSeries,
  InvestOption,
  ReviewActivity,
  ReviewEvent,
  RunStep,
  ScanRow,
  TaxFinding,
} from '@/lib/events'
import type { BankAccount, Proposal, Receipt } from '@/lib/money'

// ---------------------------------------------------------------- the feed (reducer)

type Detail<K extends ReviewActivity['kind']> = Omit<Extract<ReviewActivity, { kind: K }>, 'run_id'>
export type Act<K extends ReviewActivity['kind'] = ReviewActivity['kind']> = {
  [Kind in K]: Detail<Kind> & { id: number; step: string | null }
}[K]

/** An action in the practice bank, as its events have described it so far. */
export interface ActionRun extends ActionStart {
  /** The last step that is done; -1 before the first. */
  at: number
  status: 'running' | 'done' | 'failed' | 'undone'
  receipt: Receipt | null
}

type Said = NonNullable<ActionStart['words']>

/** The receipts of a finished action, each beside its language's title and steps. */
function withReceipts(words: Said | undefined, receipts: Partial<Record<'uz' | 'ru' | 'en', Receipt>> | undefined, own: 'uz' | 'ru' | 'en', receipt: Receipt | null): Said {
  const out: Said = { ...words }
  for (const lang of ['uz', 'ru', 'en'] as const) {
    const theirs = lang === own ? receipt : receipts?.[lang]
    if (theirs) out[lang] = { ...out[lang], receipt: theirs }
  }
  return out
}

export interface Feed {
  runId: number | null
  replay: boolean
  /** The language the run's lines are written in, and whether the AI made it. */
  lang: 'uz' | 'ru' | 'en' | null
  mode: 'ai' | 'example' | null
  steps: RunStep[]
  step: string | null
  acts: Act[]
  proposals: Proposal[]
  actions: ActionRun[]
  /** The practice bank's accounts, once the stream has reported them. */
  accounts: BankAccount[] | null
  status: 'idle' | 'running' | 'done' | 'failed' | 'stopped'
  seconds: number | null
}

export const EMPTY: Feed = {
  runId: null,
  replay: false,
  lang: null,
  mode: null,
  steps: [],
  step: null,
  acts: [],
  proposals: [],
  actions: [],
  accounts: null,
  status: 'idle',
  seconds: null,
}

export const STEP_ORDER = ['read', 'sort', 'research', 'calc', 'propose'] as const
export type Step = (typeof STEP_ORDER)[number]

export function reduce(feed: Feed, event: ReviewEvent): Feed {
  switch (event.type) {
    case 'run.started':
      if (event.data.kind !== 'review') return feed
      return {
        ...EMPTY,
        accounts: feed.accounts,
        runId: event.data.run_id,
        replay: Boolean(event.data.replay),
        lang: event.data.lang ?? null,
        mode: event.data.mode,
        steps: event.data.steps,
        status: 'running',
      }
    case 'run.step':
      return event.data.run_id === feed.runId ? { ...feed, step: event.data.step } : feed
    case 'run.activity': {
      if (event.data.run_id !== feed.runId) return feed
      const { run_id: _, ...data } = event.data
      return { ...feed, acts: [...feed.acts, { ...data, id: event.id, step: feed.step } as Act] }
    }
    case 'run.finished':
      return event.data.run_id === feed.runId ? { ...feed, status: event.data.status, seconds: event.data.seconds ?? null } : feed
    case 'proposal.created': {
      const proposal = event.data.proposal
      const others = feed.proposals.filter((p) => p.id !== proposal.id)
      return { ...feed, proposals: [...others, proposal] }
    }
    case 'proposal.updated':
      return {
        ...feed,
        proposals: feed.proposals.map((p) => (p.id === event.data.id ? { ...p, status: event.data.status } : p)),
      }
    case 'action.started': {
      // Its own words are kept beside the other languages', so any of them can be shown.
      const started = event.data.action
      const own = feed.lang ?? 'uz'
      const action: ActionRun = {
        ...started,
        words: { ...started.words, [own]: { title: started.title, steps: started.steps } },
        at: -1,
        status: 'running',
        receipt: null,
      }
      return { ...feed, actions: [...feed.actions.filter((a) => a.id !== action.id), action] }
    }
    case 'action.step':
      return {
        ...feed,
        actions: feed.actions.map((a) => (a.id === event.data.action_id ? { ...a, at: Math.max(a.at, event.data.index) } : a)),
      }
    case 'action.finished':
      return {
        ...feed,
        actions: feed.actions.map((a) =>
          a.id === event.data.action_id
            ? {
                ...a,
                status: event.data.status,
                receipt: event.data.receipt,
                words: withReceipts(a.words, event.data.receipts, feed.lang ?? 'uz', event.data.receipt),
                at: event.data.status === 'done' ? a.steps.length - 1 : a.at,
              }
            : a,
        ),
      }
    case 'action.undone':
      return { ...feed, actions: feed.actions.map((a) => (a.id === event.data.action_id ? { ...a, status: 'undone' } : a)) }
    case 'bank.updated':
      return { ...feed, accounts: event.data.accounts }
    default:
      return feed
  }
}

// ---------------------------------------------------------------- beats

export type BeatType = ReviewActivity['kind']

export interface Beat {
  key: string
  type: BeatType
  act: Act
  step: string | null
}

/** The run as a list of beats, in the order the server reported them. */
export function beatsOf(feed: Feed): Beat[] {
  return feed.acts.map((act) => ({ key: `a${act.id}`, type: act.kind, act, step: act.step }))
}

/** A statement row appears every so many ms within its batch; a category chip a little faster. */
export const ROW_EVERY = 170
export const CHIP_EVERY = 110
/** A page shows as loading this long before its text appears. */
export const PAGE_OPENS = 900
/** A rate leaves the page and lands in the offers table at these moments of its beat. */
export const FLY_FROM = 700
export const FLY_LANDS = 1500

/** How long a beat stays on screen at normal pace, in ms. */
export function dwell(beat: Beat): number {
  const act = beat.act
  switch (act.kind) {
    case 'scan':
      return 500 + act.rows.length * ROW_EVERY
    case 'classify':
      return 600 + act.rows.length * CHIP_EVERY
    case 'recurring':
      return 2600
    case 'ask':
      return 3200
    case 'search':
      return Math.min(2600, 1100 + act.query.length * 32)
    case 'read':
      return 3000
    case 'offer':
      // A rate read on a page flies into the table; one from the saved list just appears.
      return act.offer.source === 'web' ? 3200 : 1400
    case 'invest':
      return 1500
    case 'calc':
      return 2300
    case 'tax':
      return 3000
    case 'propose':
      return 4000
    case 'note':
      return Math.min(3600, 1400 + act.text.length * 22)
  }
}

/** A long backlog plays faster, so the screen keeps up with the real run. */
export function pace(backlog: number): number {
  if (backlog > 24) return 0.25
  if (backlog > 12) return 0.4
  if (backlog > 6) return 0.65
  return 1
}

/** How much of its time a beat gets when others wait behind it. The work may hurry; a result
 * (a figure, a tax, a question, a proposal) always gets its full moment, and a rate enough of
 * it to be seen landing in the table. */
export function tempo(beat: Beat, backlog: number): number {
  const hurry = pace(backlog)
  switch (beat.type) {
    case 'calc':
    case 'tax':
    case 'ask':
    case 'recurring':
    case 'propose':
      return 1
    case 'offer':
    case 'invest':
      return Math.max(hurry, 0.7)
    case 'read':
    case 'search':
      return Math.max(hurry, 0.5)
    default:
      return hurry
  }
}

// ---------------------------------------------------------------- lanes
// The work is done side by side: the statement is sorted while the banks' pages are read and
// the tax rules checked. Each lane plays its own beats in the order the server reported them;
// a beat that needs another lane's work (a figure counted from the offers, a proposal) waits
// for it. Nothing is reordered within a lane, and nothing is shown that did not happen.

export type Lane = 'statement' | 'web' | 'calc' | 'tax' | 'propose'

function ownLane(type: BeatType): Lane | null {
  switch (type) {
    case 'scan':
    case 'classify':
    case 'recurring':
    case 'ask':
      return 'statement'
    case 'search':
    case 'read':
    case 'offer':
    case 'invest':
      return 'web'
    case 'calc':
      return 'calc'
    case 'tax':
      return 'tax'
    case 'propose':
      return 'propose'
    default:
      return null
  }
}

/** Each beat's lane; a remark belongs to the lane it was made in. */
export function lanesOf(beats: Beat[]): Lane[] {
  let last: Lane = 'statement'
  return beats.map((beat) => {
    last = ownLane(beat.type) ?? last
    return last
  })
}

/** Whether a beat in `lane` needs the earlier beat `other` (of another lane) to be over. */
function waitsFor(lane: Lane, other: Beat, otherLane: Lane): boolean {
  switch (lane) {
    case 'statement':
      return false
    // The pages are looked for once the statement has been read.
    case 'web':
      return other.type === 'scan'
    // A figure is counted from the sorted statement and from the offers found before it.
    case 'calc':
      return otherLane === 'statement' || otherLane === 'web'
    // The tax rules are checked against the sorted statement alone.
    case 'tax':
      return otherLane === 'statement'
    case 'propose':
      return true
  }
}

/** Results Centrix says aloud: one at a time, so each gets its sentence. */
const SPOKEN = new Set<BeatType>(['calc', 'tax', 'propose', 'ask', 'recurring'])

/** Which beat Centrix talks about when several are at work: a result, then the research, then the sorting. */
function weight(type: BeatType): number {
  if (type === 'propose') return 5
  if (SPOKEN.has(type)) return 4
  if (type === 'note') return 3
  if (type === 'search' || type === 'read' || type === 'offer' || type === 'invest') return 2
  return 1
}

// ---------------------------------------------------------------- the player

interface Slot {
  /** When the beat came on screen (clock ms), and how long it works. */
  start: number
  dur: number
}

export interface LaneNow {
  beat: Beat
  /** ms since it appeared. */
  age: number
  /** Still at work (false once its time is up and it only waits for what comes next). */
  busy: boolean
}

export interface Player {
  /** How many beats have come on screen. */
  started: number
  /** ms each beat on screen has been there. */
  ages: Map<string, number>
  /** The beats at work just now, by key. */
  latest: Set<string>
  /** The newest beat of each lane. */
  lanes: Partial<Record<Lane, LaneNow>>
  /** The beat Centrix talks about, and ms since it appeared. */
  lead: Beat | null
  inBeat: number
  /** ms since the first beat appeared (frozen at the end). */
  elapsed: number
  /** Everything reported so far is on screen, and the run is still going. */
  waiting: boolean
  /** The run is over and everything has been shown. */
  ended: boolean
  /** A finished run is opening on its end while its events still arrive. */
  opening: boolean
  /** Start over; with `keep`, the first `keep` beats count as already shown (the same review
   * in another language goes on from where the screen was). */
  restart: (keep?: number) => void
}

/** The longest a beat waits for Centrix to finish saying its line, in ms. */
export const HOLD_MAX = 7000

const NO_SLOTS: Map<string, Slot> = new Map()

/** Start every beat that can start at `t`; returns `slots` itself when none can. */
function schedule(beats: Beat[], lanes: Lane[], slots: Map<string, Slot>, t: number, held: string | null, speed: number): Map<string, Slot> {
  let out = slots
  const put = (key: string, slot: Slot) => {
    if (out === slots) out = new Map(slots)
    out.set(key, slot)
  }
  const over = (index: number) => {
    const key = beats[index].key
    const slot = out.get(key)
    return slot !== undefined && t >= slot.start + slot.dur + (key === held ? HOLD_MAX : 0)
  }
  const tried = new Set<Lane>()
  for (let i = 0; i < beats.length; i++) {
    const beat = beats[i]
    const lane = lanes[i]
    if (out.has(beat.key) || tried.has(lane)) continue
    tried.add(lane) // only the next beat of each lane may start
    let free = true
    for (let j = i - 1; j >= 0 && free; j--) {
      if (lanes[j] === lane) {
        free = over(j)
        break
      }
    }
    if (!free) continue
    let clear = true
    for (let j = 0; j < i && clear; j++) {
      if (lanes[j] !== lane && waitsFor(lane, beats[j], lanes[j]) && !over(j)) clear = false
    }
    if (!clear) continue
    if (SPOKEN.has(beat.type) && beats.some((other, j) => j !== i && SPOKEN.has(other.type) && out.has(other.key) && !over(j))) continue
    // A remark made in passing is shown only when nothing newer waits behind it.
    if (beat.type === 'note' && i < beats.length - 1) {
      put(beat.key, { start: t, dur: 0 })
      tried.delete(lane)
      continue
    }
    let backlog = 0
    for (let j = i + 1; j < beats.length; j++) if (lanes[j] === lane) backlog++
    put(beat.key, { start: t, dur: (dwell(beat) * tempo(beat, backlog)) / speed })
  }
  return out
}

/** `saying`: the beat whose line Centrix is saying aloud just now, if any; it stays on screen meanwhile. */
export function usePlayer(beats: Beat[], status: Feed['status'], openAtEnd: boolean, saying: string | null = null, speed = 1): Player {
  const [slots, setSlots] = useState<Map<string, Slot>>(NO_SLOTS)
  const [first, setFirst] = useState<number | null>(null)
  const [stopped, setStopped] = useState<number | null>(null)
  const [now, setNow] = useState(() => Date.now())
  const jumped = useRef(false)
  const keep = useRef(0)
  const [opening, setOpening] = useState(false)
  const over = status === 'done' || status === 'failed' || status === 'stopped'
  const lanes = useMemo(() => lanesOf(beats), [beats])

  // A run that ended before the screen opened starts at its end, and stays there while the
  // rest of its events arrive (they come one by one).
  useEffect(() => {
    if (!openAtEnd || !beats.length || (jumped.current && !opening)) return
    const t = Date.now()
    setSlots(new Map(beats.map((beat) => [beat.key, { start: t - 60_000, dur: 0 }])))
    if (!jumped.current) {
      jumped.current = true
      setOpening(true)
      setFirst(t)
      setStopped(t)
    }
  }, [openAtEnd, beats, opening])

  const t = stopped ?? now
  // The beat on screen in each lane, and the one Centrix talks about.
  const ages = new Map<string, number>()
  const current: Partial<Record<Lane, LaneNow & { end: number }>> = {}
  let lastEnd = 0
  let started = 0
  beats.forEach((beat, index) => {
    const slot = slots.get(beat.key)
    if (!slot) return
    started++
    ages.set(beat.key, Math.max(0, t - slot.start))
    lastEnd = Math.max(lastEnd, slot.start + slot.dur)
    if (beat.type === 'note' && slot.dur === 0) return
    current[lanes[index]] = { beat, age: Math.max(0, t - slot.start), busy: t < slot.start + slot.dur, end: slot.start + slot.dur }
  })
  // While Centrix says a beat's line, that beat stays (a little longer at most), unless much is
  // waiting behind it.
  const held = saying !== null && beats.length - started <= 6 ? saying : null
  const atWork = (item: LaneNow & { end: number }) => t < item.end + (item.beat.key === held ? HOLD_MAX : 0)
  for (const item of Object.values(current)) item.busy = atWork(item)
  // A beat is staged and marked as new only while it is at work.
  const latest = new Set(Object.values(current).filter((item) => item.busy).map((item) => item.beat.key))
  let lead: (LaneNow & { end: number }) | null = null
  for (const item of Object.values(current)) {
    if (!lead) lead = item
    else if (item.busy !== lead.busy) lead = item.busy ? item : lead
    else if (item.busy) {
      // Of the beats at work: the weightier, then the one that began first.
      const more = weight(item.beat.type) - weight(lead.beat.type)
      if (more > 0 || (more === 0 && item.age > lead.age)) lead = item
    } else if (item.age < lead.age) lead = item // at rest: the newest
  }
  const resting = Object.values(current).every((item) => !item.busy)

  const allShown = beats.length > 0 && started === beats.length
  const ended = over && ((allShown && resting && stopped !== null) || beats.length === 0)
  useEffect(() => {
    if (ended) return
    const timer = window.setInterval(() => setNow(Date.now()), 100)
    return () => window.clearInterval(timer)
  }, [ended])

  useEffect(() => {
    if (ended || stopped !== null) return
    if (keep.current > 0) {
      // Picking up where the screen was: the beats shown before count as shown.
      if (!beats.length) return
      const past = now - 60_000
      setSlots(new Map(beats.slice(0, keep.current).map((beat) => [beat.key, { start: past, dur: 0 }])))
      if (first === null) setFirst(now)
      keep.current = 0
      return
    }
    const next = schedule(beats, lanes, slots, now, held, speed)
    if (next !== slots) {
      setSlots(next)
      if (first === null) setFirst(now)
    } else if (over && allShown && now - lastEnd >= 900 && !(held !== null && now - lastEnd < 900 + HOLD_MAX)) {
      setStopped(now)
    }
  }, [now, beats, lanes, slots, held, speed, first, over, ended, stopped, allShown, lastEnd])

  return {
    started,
    ages,
    latest,
    lanes: current,
    lead: lead?.beat ?? null,
    inBeat: lead?.age ?? 0,
    elapsed: first === null ? 0 : Math.max(0, t - first),
    waiting: !over && allShown && resting,
    ended,
    opening: opening && !ended,
    restart: (kept = 0) => {
      const t0 = Date.now()
      jumped.current = false
      keep.current = Math.max(0, kept)
      setOpening(false)
      setSlots(NO_SLOTS)
      if (!kept) setFirst(null)
      setStopped(null)
      setNow(t0)
    },
  }
}

// ---------------------------------------------------------------- what is on screen

export type WindowId = 'statement' | 'browser' | 'offers' | 'figures' | 'proposals' | 'bank'

export function windowOf(type: BeatType): WindowId | null {
  switch (type) {
    case 'scan':
    case 'classify':
    case 'recurring':
    case 'ask':
      return 'statement'
    case 'search':
    case 'read':
      return 'browser'
    case 'offer':
    case 'invest':
      return 'offers'
    case 'calc':
    case 'tax':
      return 'figures'
    case 'propose':
      return 'proposals'
    default:
      return null
  }
}

export interface Question {
  id: string | number
  txnId: number
  text: string
  options: { id: string; label: string }[]
}

export interface StatementRow extends ScanRow {
  category: string | null
  confidence: number | null
  recurring: RecurringSeries | null
  question: Question | null
}

export interface OfferRow extends OfferFact {
  key: string
  quote: string
}

export interface CalcTile {
  key: string
  tool: string
  text: string
  figures: LabelledFigure[]
}

export interface TaxRow {
  key: string
  text: string
  finding: TaxFinding
  rule: { label: string; source: string }
}

export interface ReviewState {
  rows: StatementRow[]
  /** The newest row on screen, for the cursor and the scroll. */
  freshRow: number | null
  linesRead: number
  linesTotal: number
  sortedShare: number
  series: RecurringSeries[]
  questions: Question[]
  /** What the browser window shows, as the browser component reads it. */
  browser: BrowserBeat | null
  /** ms the browser has shown it (large once its beat is past). */
  browserFor: number
  offers: OfferRow[]
  freshOffer: string | null
  /** Places for money besides a deposit, as they landed. */
  investments: InvestOption[]
  freshInvest: string | null
  /** One tile per calculator; a later run of the same calculator replaces the earlier. */
  calcs: CalcTile[]
  freshCalc: string | null
  taxes: TaxRow[]
  freshTax: string | null
  /** Proposals in the order they landed. */
  proposalIds: number[]
  freshProposal: number | null
  sources: number
}

export function host(url: string | null | undefined): string {
  if (!url) return ''
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

/** How the page writes a rate: "20%", "20,5 %". Null when the passage does not show it. */
export function rateInQuote(quote: string, rate: number): string | null {
  for (const match of quote.matchAll(/(\d+(?:[.,]\d+)?)\s?%/g)) {
    if (Math.abs(Number(match[1].replace(',', '.')) - rate) < 0.001) return match[0]
  }
  return null
}

/**
 * The screen with the beats in `ages` on it. A beat still at work (`latest`) is applied
 * as far as its age allows: its rows arrive one by one, its page loads before it shows, its
 * rate lands when the flight ends. `still`: no staging (reduced motion).
 */
export function reviewAt(beats: Beat[], ages: Map<string, number>, latest: Set<string>, still: boolean, fly = true): ReviewState {
  const rows = new Map<number, StatementRow>()
  const state: ReviewState = {
    rows: [],
    freshRow: null,
    linesRead: 0,
    linesTotal: 0,
    sortedShare: 0,
    series: [],
    questions: [],
    browser: null,
    browserFor: 99_999,
    offers: [],
    freshOffer: null,
    investments: [],
    freshInvest: null,
    calcs: [],
    freshCalc: null,
    taxes: [],
    freshTax: null,
    proposalIds: [],
    freshProposal: null,
    sources: 0,
  }
  const pages = new Set<string>()
  const titles = new Map<string, string>()
  const calcs = new Map<string, CalcTile>()

  beats.forEach((beat) => {
    const inBeat = ages.get(beat.key)
    if (inBeat === undefined) return
    const act = beat.act
    const current = latest.has(beat.key)
    const staged = current && !still
    switch (act.kind) {
      case 'scan': {
        const take = staged ? Math.min(act.rows.length, Math.floor(inBeat / ROW_EVERY) + 1) : act.rows.length
        const before = state.linesRead
        for (const row of act.rows.slice(0, take)) {
          rows.set(row.id, { ...row, category: null, confidence: null, recurring: null, question: null })
          if (current) state.freshRow = row.id
        }
        // The count moves with the rows, so the top bar never runs ahead of the list.
        state.linesRead = Math.round(before + ((act.done - before) * take) / Math.max(1, act.rows.length))
        state.linesTotal = act.total
        break
      }
      case 'classify': {
        const take = staged ? Math.min(act.rows.length, Math.floor(inBeat / CHIP_EVERY) + 1) : act.rows.length
        const before = state.sortedShare
        for (const item of act.rows.slice(0, take)) {
          const row = rows.get(item.id)
          if (!row) continue
          row.category = item.category
          row.confidence = item.confidence
          if (current) state.freshRow = item.id
        }
        state.sortedShare = before + ((act.sorted_share - before) * take) / Math.max(1, act.rows.length)
        break
      }
      case 'recurring':
        state.series = act.series
        for (const row of rows.values()) {
          row.recurring = act.series.find((s) => s.counterparty === row.counterparty) ?? row.recurring
        }
        break
      case 'ask': {
        const question: Question = { id: act.question_id, txnId: act.txn_id, text: act.text, options: act.options }
        state.questions.push(question)
        const row = rows.get(act.txn_id)
        if (row) row.question = question
        if (current) state.freshRow = act.txn_id
        break
      }
      case 'search':
        state.browser = {
          key: beat.key,
          type: 'search',
          step: beat.step,
          act: { id: act.id, kind: 'search', text: act.text, url: null, step: beat.step, query: act.query, sites: act.sites },
        }
        state.browserFor = current ? inBeat : 99_999
        break
      case 'read':
        pages.add(act.url)
        titles.set(act.url, act.title)
        titles.set(act.domain, act.title)
        state.browser = {
          key: beat.key,
          type: staged && inBeat < PAGE_OPENS ? 'open' : 'page',
          step: beat.step,
          act: {
            id: act.id,
            kind: 'read',
            text: act.text,
            url: act.url,
            step: beat.step,
            domain: act.domain,
            title: act.title,
            excerpt: act.excerpt,
            trusted: act.trusted,
          },
        }
        state.browserFor = current ? Math.max(0, inBeat - (staged ? PAGE_OPENS : 0)) : 99_999
        break
      case 'offer': {
        const offer = act.offer
        const domain = host(offer.url)
        if (offer.source === 'web') {
          pages.add(offer.url)
          state.browser = {
            key: beat.key,
            type: 'fact',
            step: beat.step,
            act: {
              id: act.id,
              kind: 'calc',
              text: act.text,
              url: offer.url,
              step: beat.step,
              domain,
              trusted: true,
              fact: {
                label: `${offer.bank} · ${offer.name}`,
                value: offer.rate,
                unit: '%',
                quote: act.quote,
                figure: rateInQuote(act.quote, offer.rate),
                url: offer.url,
                domain,
                title: titles.get(offer.url) ?? titles.get(domain) ?? offer.bank,
              },
            },
          }
          state.browserFor = current ? inBeat : 99_999
        }
        const flying = staged && fly && offer.source === 'web'
        if (!flying || inBeat >= FLY_LANDS) {
          state.offers = [...state.offers.filter((o) => o.id !== offer.id), { ...offer, key: beat.key, quote: act.quote }]
          if (current) state.freshOffer = beat.key
        }
        break
      }
      case 'invest':
        state.investments = [...state.investments.filter((o) => o.key !== act.option.key), act.option]
        if (current) state.freshInvest = act.option.key
        break
      case 'calc': {
        calcs.delete(act.tool)
        calcs.set(act.tool, { key: beat.key, tool: act.tool, text: act.text, figures: act.figures })
        if (current) state.freshCalc = act.tool
        break
      }
      case 'tax':
        state.taxes.push({ key: beat.key, text: act.text, finding: act.finding, rule: act.rule })
        if (current) state.freshTax = beat.key
        break
      case 'propose':
        if (!state.proposalIds.includes(act.proposal_id)) state.proposalIds.push(act.proposal_id)
        if (current) state.freshProposal = act.proposal_id
        break
      case 'note':
        break
    }
  })

  state.rows = [...rows.values()]
  state.calcs = [...calcs.values()]
  state.sources = pages.size
  return state
}

/** The offer to point at: the highest rate among those that let money out any day. */
export function bestFlexible(offers: OfferRow[]): OfferRow | null {
  const flexible = offers.filter((o) => o.flexible && o.kind === 'deposit')
  if (flexible.length < 2) return null
  return flexible.reduce((best, o) => (o.rate > best.rate ? o : best))
}
