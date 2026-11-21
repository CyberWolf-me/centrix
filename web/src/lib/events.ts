// The server's live stream for one business. Everything that changes arrives here,
// so screens never poll.

import { useEffect, useLayoutEffect, useRef } from 'react'
import type { BankAccount, Obligation, Proposal, ProposalStatus, Receipt, Txn } from './money'

export interface RunStep {
  id: string
  label: string
}

/** A figure copied from a calculator: the screen names it by `key` and formats it by `unit`. */
export interface CalcFigure {
  key: string
  value: number
  unit: string
}

/** An official figure read from the Statistics Agency. */
export interface StatFigure {
  label: string
  value: number
  unit: string
  period: string
  previous?: { value: number; period: string } | null
  place?: string
}

/**
 * The real content of a step, for the research screen (backend app/agent/narrate.py).
 * All optional: older runs and simple lines have none of it.
 */
export interface ActivityDetail {
  /** search: start | results; read: start | done; a failed search or read: failed. */
  phase?: 'start' | 'results' | 'done' | 'failed'
  query?: string
  sites?: string[]
  results?: { title: string; url: string; domain: string; trusted: boolean; snippet?: string }[]
  domain?: string
  title?: string
  /** A passage of the page (≤ 300 characters), its own text. */
  excerpt?: string
  trusted?: boolean
  /** "stat": an official figure from the Statistics Agency. */
  source?: 'stat'
  figures?: (CalcFigure | StatFigure)[]
  /** The calculator or check used. */
  tool?: string
  regime?: string
  checked?: number
  /** A figure taken from a page, with the sentence it stands in; `figure` is how the page writes it. */
  fact?: {
    label: string
    value: number
    unit: string | null
    quote: string
    figure: string | null
    url: string
    domain: string
    title: string
  }
  section?: string
  radius?: number
}

// ---------------------------------------------------------------- the money review
// docs/SPEC-money.md, section 5: what a `review` run reports while it reads a statement,
// researches offers, counts and proposes.

export interface ScanRow {
  id: number
  date: string
  counterparty: string
  amount: number
  direction: 'in' | 'out'
}

export interface ClassifiedRow {
  id: number
  category: string
  lane: 'personal' | 'business'
  confidence: number
}

export interface RecurringSeries {
  key: string
  counterparty: string
  amount: number
  kind: 'subscription' | 'utility' | 'loan' | 'instalment' | 'income' | 'rent' | 'transfer'
  times: number
}

/** An offer as the run reports it when it is found on a page or in the products file. */
export interface OfferFact {
  id: number
  kind: 'deposit' | 'loan' | 'cashback' | 'plan'
  bank: string
  name: string
  /** % a year. */
  rate: number
  term_months: number | null
  flexible: boolean
  url: string
  as_of: string
  source: 'web' | 'file'
}

/**
 * A calculator's figure, named in the run's language. `unit`: som, share (0..1), percent, days,
 * months, points, count. `key` and `effect` are optional: when the server sends them the screen
 * can draw the figure in its own tile (a meter, a score); without them it is a labelled value.
 */
export interface LabelledFigure {
  label: string
  value: number
  unit: string
  key?: string
  effect?: '+' | '-'
}

export interface TaxFinding {
  kind: 'rent_undeclared' | 'tuition_refund' | 'foreign_income'
  base: number
  tax: number
  due: string | null
}

/** A place for money besides a deposit, as the rules file gives it (money/rules/investments.yaml). */
export interface InvestOption {
  key: string
  kind: 'bond' | 'gold' | 'shares' | 'business' | 'crypto'
  provider: string
  name: string
  /** % a year, only where the source publishes one. */
  rate: number | null
  term_months: number | null
  /** What the money risks, by the source's own words. */
  tone: 'low' | 'medium' | 'high'
  chip: string
  note: string
  tax: string
  url: string
  as_of: string | null
  /** Gold: the smallest bar's price and weight; how the price moved since `before`, and what
   * buying then and selling back today gives (both in percent). */
  price: number | null
  price_grams: number | null
  price_change: number | null
  sold_back: number | null
  before: string | null
}

export type ReviewActivity = { run_id: number; text: string } & (
  | { kind: 'scan'; topic: 'statement'; rows: ScanRow[]; done: number; total: number }
  | { kind: 'classify'; topic: 'statement'; rows: ClassifiedRow[]; sorted_share: number }
  | { kind: 'recurring'; topic: 'statement'; series: RecurringSeries[] }
  | { kind: 'ask'; topic: 'statement'; question_id: string | number; txn_id: number; options: { id: string; label: string }[] }
  | { kind: 'search'; topic: 'web'; query: string; sites?: string[] }
  | { kind: 'read'; topic: 'web'; url: string; domain: string; title: string; excerpt: string; trusted: boolean }
  | { kind: 'offer'; topic: 'offers'; offer: OfferFact; quote: string }
  | { kind: 'invest'; topic: 'offers'; option: InvestOption }
  | { kind: 'calc'; topic: 'calc'; tool: string; figures: LabelledFigure[] }
  | { kind: 'tax'; topic: 'tax'; finding: TaxFinding; rule: { label: string; source: string } }
  | { kind: 'propose'; topic: 'proposals'; proposal_id: number }
  | { kind: 'note'; topic?: string }
)

/** An action as `action.started` announces it: its steps are the lines the bank window ticks. */
export interface ActionStart {
  id: number
  proposal_id: number | null
  type: string
  title: string
  steps: string[]
  /** The title and steps (and, once done, the receipt) in the other languages. */
  words?: Partial<Record<'uz' | 'ru' | 'en', { title?: string; steps?: string[]; receipt?: Receipt | null }>>
}

export type ServerEvent =
  | { type: 'business.created'; id: number; data: Record<string, never> }
  | { type: 'results.updated'; id: number; data: { version: number; source: string } }
  | { type: 'plan.section_saved'; id: number; data: { section: string; language: string; author: string; checked: number } }
  | { type: 'plan.section_rejected'; id: number; data: { section: string } }
  | { type: 'fact.recorded'; id: number; data: { id: number; label: string; value: number; unit: string; source_url: string } }
  | { type: 'run.started'; id: number; data: { run_id: number; kind: 'plan' | 'chat' | 'review'; mode: 'ai' | 'example'; steps: RunStep[]; replay?: boolean; /** The language the run's lines are written in. */ lang?: 'uz' | 'ru' | 'en' } }
  | { type: 'run.step'; id: number; data: { run_id: number; step: string } }
  | {
      type: 'run.activity'
      id: number
      data: {
        run_id: number
        kind: 'search' | 'read' | 'calc' | 'write' | 'note'
        text: string
        url: string | null
        /** Which chapter of the research screen a line belongs to, when the kind does not say. */
        topic?: 'site'
      } & ActivityDetail
    }
  | { type: 'run.finished'; id: number; data: { run_id: number; kind: 'plan' | 'chat' | 'review'; mode: 'ai' | 'example'; status: 'done' | 'failed' | 'stopped'; detail: string; cost_usd: number | null; seconds: number } }
  | { type: 'chat.message'; id: number; data: { id: number; role: 'user' | 'assistant'; text: string; unverified: boolean } }
  | { type: 'site.updated'; id: number; data: { lat: number | null; lon: number | null } }
  // The money engine (docs/SPEC-money.md, section 5).
  | { type: 'proposal.created'; id: number; data: { proposal: Proposal } }
  | { type: 'proposal.updated'; id: number; data: { id: number; status: ProposalStatus } }
  | { type: 'action.started'; id: number; data: { action: ActionStart } }
  | { type: 'action.step'; id: number; data: { action_id: number; index: number } }
  | { type: 'action.finished'; id: number; data: { action_id: number; status: 'done' | 'failed'; receipt: Receipt | null; receipts?: Partial<Record<'uz' | 'ru' | 'en', Receipt>> } }
  | { type: 'action.undone'; id: number; data: { action_id: number } }
  | { type: 'ledger.entry_added'; id: number; data: { txn?: Txn; obligation?: Obligation } }
  | { type: 'bank.updated'; id: number; data: { accounts: BankAccount[] } }

/**
 * The same stream as a `review` run's screen reads it: its `run.activity` lines carry the
 * review's own kinds (scan, classify, offer...). Kept beside `ServerEvent` so the research
 * screen's reducer keeps its narrower activity type.
 */
export type ReviewEvent =
  | Exclude<ServerEvent, { type: 'run.activity' }>
  | { type: 'run.activity'; id: number; data: ReviewActivity }

const TYPES: ServerEvent['type'][] = [
  'business.created',
  'results.updated',
  'plan.section_saved',
  'plan.section_rejected',
  'fact.recorded',
  'run.started',
  'run.step',
  'run.activity',
  'run.finished',
  'chat.message',
  'site.updated',
  'proposal.created',
  'proposal.updated',
  'action.started',
  'action.step',
  'action.finished',
  'action.undone',
  'ledger.entry_added',
  'bank.updated',
]

/**
 * Listens to a business's events. `from: 'start'` replays its whole history first,
 * `from: 'now'` (the default) only reports what happens after the screen opened.
 */
export function useBusinessEvents<E extends { type: string } = ServerEvent>(
  businessId: string | undefined,
  onEvent: (event: E) => void,
  from: 'start' | 'now' = 'now',
): void {
  const handler = useRef(onEvent)
  useLayoutEffect(() => {
    handler.current = onEvent
  })

  useEffect(() => {
    if (!businessId) return
    let source: EventSource | null = null
    let closed = false

    const open = async () => {
      let after = 0
      if (from === 'now') {
        try {
          const response = await fetch(`/api/businesses/${businessId}/events/last`)
          if (response.ok) after = (await response.json()).last_id
        } catch {
          // Without the marker we replay history, which is harmless.
        }
      }
      if (closed) return
      source = new EventSource(`/api/businesses/${businessId}/events?after=${after}`)
      for (const type of TYPES) {
        source.addEventListener(type, (message) => {
          const event = message as MessageEvent<string>
          handler.current({
            type,
            id: Number(event.lastEventId),
            data: JSON.parse(event.data),
          } as unknown as E)
        })
      }
    }
    void open()

    return () => {
      closed = true
      source?.close()
    }
  }, [businessId, from])
}
