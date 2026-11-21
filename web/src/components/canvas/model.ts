// The review canvas's model. The server's events are the facts (what Mizon did to the statement,
// what it read, counted and proposed, in order). The reducer keeps them; the player (the same
// one as the research screen's, with this screen's timings) decides when the viewer sees each
// step; `reviewAt` says what is on screen after that many steps. Nothing here invents a step.

import { useEffect, useRef, useState } from 'react'
import type { Beat as BrowserBeat } from '@/components/run/model'
import type {
  ActionStart,
  LabelledFigure,
  OfferFact,
  RecurringSeries,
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

export interface Feed {
  runId: number | null
  replay: boolean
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

export function reduce(feed: Feed, event: ReviewEvent): Feed {
  switch (event.type) {
    case 'run.started':
      if (event.data.kind !== 'review') return feed
      return {
        ...EMPTY,
        accounts: feed.accounts,
        runId: event.data.run_id,
        replay: Boolean(event.data.replay),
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
      const action: ActionRun = { ...event.data.action, at: -1, status: 'running', receipt: null }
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
            ? { ...a, status: event.data.status, receipt: event.data.receipt, at: event.data.status === 'done' ? a.steps.length - 1 : a.at }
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
      return Math.max(hurry, 0.7)
    case 'read':
    case 'search':
      return Math.max(hurry, 0.5)
    default:
      return hurry
  }
}

// ---------------------------------------------------------------- the player
// The research screen's player (components/run/model.ts `usePlayer`), with the dwell time
// passed in so it can pace this screen's beats; that file keeps its own for its own beats.

export interface Player {
  /** Index of the beat on screen; -1 before the first. */
  index: number
  /** ms since the beat on screen appeared. */
  inBeat: number
  /** ms since the first beat appeared (frozen at the end). */
  elapsed: number
  /** Everything reported so far is on screen, and the run is still going. */
  waiting: boolean
  /** The run is over and everything has been shown. */
  ended: boolean
  /** A finished run is opening on its end while its events still arrive. */
  opening: boolean
  restart: () => void
}

/** The longest a beat waits for Mizon to finish saying its line, in ms. */
export const HOLD_MAX = 7000

export function usePlayer(beats: Beat[], status: Feed['status'], openAtEnd: boolean, hold = false, speed = 1): Player {
  const [index, setIndex] = useState(-1)
  const [since, setSince] = useState(() => Date.now())
  const [first, setFirst] = useState<number | null>(null)
  const [stopped, setStopped] = useState<number | null>(null)
  const [now, setNow] = useState(() => Date.now())
  const jumped = useRef(false)
  const [opening, setOpening] = useState(false)
  const over = status === 'done' || status === 'failed' || status === 'stopped'

  // A run that ended before the screen opened starts at its end, and stays there while the
  // rest of its events arrive (they come one by one).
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
      const need = current ? (dwell(current) * tempo(current, backlog)) / speed : 400
      const held = hold && current !== null && backlog <= 6 && t - since < need + HOLD_MAX
      if (t - since >= need && !held) {
        // A remark made in passing is shown only when nothing newer waits behind it.
        let next = index + 1
        while (next < beats.length - 1 && beats[next].type === 'note') next++
        setIndex(next)
        setSince(t)
        if (first === null) setFirst(t)
      }
    } else if (
      over &&
      beats.length &&
      index >= 0 &&
      t - since >= dwell(beats[index]) / speed + 900 &&
      !(hold && t - since < dwell(beats[index]) + 900 + HOLD_MAX)
    ) {
      setStopped(t)
    }
  }, [now, index, beats, since, first, over, ended, hold, speed])

  const t = stopped ?? now
  return {
    index,
    inBeat: Math.max(0, t - since),
    elapsed: first === null ? 0 : Math.max(0, t - first),
    waiting: !over && index >= beats.length - 1 && index >= 0 && now - since >= (beats[index] ? dwell(beats[index]) : 0),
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
 * The screen after `shown` beats. The beat on screen is applied as far as `inBeat` allows: its
 * rows arrive one by one, its page loads before it shows, its rate lands when the flight ends.
 * `still`: no staging (reduced motion).
 */
export function reviewAt(beats: Beat[], shown: number, inBeat: number, still: boolean, fly = true): ReviewState {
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

  beats.slice(0, shown).forEach((beat, index) => {
    const act = beat.act
    const current = index === shown - 1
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
