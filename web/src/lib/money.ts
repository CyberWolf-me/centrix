// The money engine's shapes and calls (docs/SPEC-money.md): a workspace, its ledger, the offers
// found for it, the proposals Centrix makes and the actions it runs in the practice bank.
// Amounts are whole so'm; dates are ISO `YYYY-MM-DD`.

import { ApiError, call, json, type Lang } from './api'
import type { InvestOption, LabelledFigure, RecurringSeries, RunStep } from './events'

export type WorkspaceKind = 'startup' | 'personal' | 'business'
export type Lane = 'personal' | 'business'

export interface PersonalProfile {
  name: string
  /** The monthly salary the person stated at the start. */
  salary?: number
  salary_day?: number
  goal?: { kind: string; amount: number; months: number } | null
  cushion_months?: number
}

export interface BusinessProfile {
  name: string
  activity?: string
  regime?: 'yatt' | 'self_employed' | 'llc'
  staff?: number
  district?: string
}

// ---------------------------------------------------------------- the ledger

export type TaxClass = 'salary' | 'rent' | 'business_income' | 'business_expense' | 'transfer' | 'none'

export interface Txn {
  id: number
  date: string
  /** Always above zero; `direction` says which way it went. */
  amount: number
  direction: 'in' | 'out'
  counterparty: string
  note: string
  channel: 'card' | 'cash' | 'transfer'
  source: 'statement' | 'voice' | 'manual' | 'bank'
  account: 'card' | 'cash'
  category: string
  lane: Lane
  tax_class: TaxClass | null
  recurring_key: string | null
  confidence: number
  needs_review: boolean
  balance_after: number | null
}

export interface Obligation {
  id: number
  kind: 'lent' | 'borrowed' | 'instalment' | 'loan' | 'gap' | 'receivable' | 'payable'
  counterparty: string
  amount: number
  monthly: number | null
  due: string | null
  months_left: number | null
  status: 'open' | 'closed'
  source: string
  note: string
}

export interface Offer {
  id: number
  kind: 'deposit' | 'loan' | 'cashback' | 'plan'
  bank: string
  name: string
  /** % a year. */
  rate: number
  term_months: number | null
  min_amount: number
  max_amount: number | null
  /** Money can be taken out at any time. */
  flexible: boolean
  capitalised: boolean
  url: string
  as_of: string
  source: 'web' | 'file'
  fact_id: number | null
  run_id: number | null
  note: string
}

// ---------------------------------------------------------------- proposals and actions

export type ActionType =
  | 'open_deposit'
  | 'transfer'
  | 'cancel_subscription'
  | 'set_sweep'
  | 'set_setaside'
  | 'open_pot'
  | 'order_card'
  | 'prepare_declaration'
  | 'send_reminder'
  | 'loan_application'
  | 'schedule_payment'

export type Tier = 'auto' | 'ask' | 'never'
export type ProposalStatus = 'proposed' | 'approved' | 'executing' | 'done' | 'declined' | 'undone' | 'failed'

/** The jury's chain: every proposal is these four sentences. */
export interface ProposalSteps {
  analysis: string
  understanding: string
  decision: string
  action: string
}

export interface Evidence {
  txn_ids: number[]
  fact_ids: number[]
  offer_ids: number[]
  figures: LabelledFigure[]
}

/** A proposal's words in one language (the server writes every language when it is made). */
export interface ProposalWords {
  title: string
  steps: Partial<ProposalSteps>
  impact_label: string
  risks: string[]
  /** The labels of `evidence.figures`, in their order. */
  figures: string[]
}

export interface Proposal {
  id: number
  run_id: number | null
  kind: string
  lane: Lane
  language: Lang
  /** The same proposal in the other languages: the screen changes language at once. */
  words?: Partial<Record<Lang, ProposalWords>>
  title: string
  steps: ProposalSteps
  impact_monthly: number
  impact_yearly: number
  impact_label: string
  risks: string[]
  evidence: Evidence
  action: { type: ActionType; params: Record<string, unknown> }
  /** What the mandate said when the proposal was made. */
  tier: Tier
  confidence: 'high' | 'medium' | 'low'
  author: 'agent' | 'rules'
  status: ProposalStatus
  created_at: string
  decided_at: string | null
}

export interface Receipt {
  title: string
  lines: { label: string; value: string | number }[]
  reference: string
}

/** An action's words in one language. */
export interface ActionWords {
  title?: string
  steps?: string[]
  receipt?: Receipt | null
}

/** The proposal as the screen's language words it. A proposal written before every language
 * was kept, or not in this one, reads as it was written. */
export function proposalIn(proposal: Proposal, lang: Lang): Proposal {
  const said = proposal.words?.[lang]
  if (!said?.title) return proposal
  const figures = proposal.evidence?.figures ?? []
  const labelled = said.figures?.length === figures.length ? figures.map((f, i) => ({ ...f, label: said.figures[i] })) : figures
  return {
    ...proposal,
    language: lang,
    title: said.title,
    steps: { ...proposal.steps, ...said.steps },
    impact_label: said.impact_label ?? '',
    risks: said.risks ?? [],
    evidence: { ...proposal.evidence, figures: labelled },
  }
}

/** The action (its title, steps and receipt) as the screen's language words it. */
export function actionIn<A extends { title?: string; steps: (string | { text: string; at: string | null })[]; receipt?: Receipt | null; words?: Partial<Record<Lang, ActionWords>> }>(
  action: A,
  lang: Lang,
): A {
  const said = action.words?.[lang]
  if (!said) return action
  const steps =
    said.steps?.length === action.steps.length
      ? action.steps.map((step, i) => (typeof step === 'string' ? said.steps![i] : { ...step, text: said.steps![i] }))
      : action.steps
  return { ...action, title: said.title ?? action.title, steps, receipt: action.receipt ? (said.receipt ?? action.receipt) : action.receipt }
}

/** One run of an action in the practice bank (the `action_log` row). */
export interface Action {
  id: number
  proposal_id: number | null
  type: ActionType
  params?: Record<string, unknown>
  /** The same action in the other languages. */
  words?: Partial<Record<Lang, ActionWords>>
  title?: string
  status: 'running' | 'done' | 'undone' | 'failed'
  steps: (string | { text: string; at: string | null })[]
  receipt: Receipt | null
  decided_by?: 'user' | 'mandate'
  /** Until when "Undo" works; null for drafts. */
  undo_until: string | null
  created_at?: string
  undone_at?: string | null
}

export interface MandateRule {
  action_type: ActionType
  tier: Tier
  /** So'm; applies to `auto`. */
  limit: number
}

// ---------------------------------------------------------------- the practice bank

export interface BankAccount {
  id: number
  kind: 'card' | 'deposit' | 'pot'
  name: string
  bank: string
  balance: number
  rate: number | null
  opened_on: string | null
  status: 'open' | 'closed'
  meta?: Record<string, unknown>
}

// ---------------------------------------------------------------- the workspace view

/** One calendar month of the statement. */
export interface MonthRow {
  month: string
  income: number
  outflow: number
  net: number
  full: boolean
}

export interface SpendingSummary {
  months: string[]
  by_category: { category: string; total: number; monthly: number; share: number }[]
  income_monthly: number
  outflow_monthly: number
  savings_rate: number
  top_merchants: { counterparty: string; total: number }[]
  /** `stated`: the income is the salary the person gave; `statement`: what came in. */
  income_source?: 'stated' | 'statement'
  rows?: number
}

/** This month against the salary (a personal workspace). */
export interface MonthView {
  month: string
  day: string
  days: number
  days_left: number
  income: number
  income_source: 'stated' | 'statement'
  earned: number
  spent: number
  left: number
  per_day: number
  /** Where spending would be by today if spread evenly. */
  pace: number
  by_category: { category: string; name: string; icon: string; total: number; share: number }[]
  count: number
  /** Each day of the month so far. */
  daily: { day: string; spent: number }[]
  /** Spent by the same day last month; null without last month's rows. */
  before: number | null
}

export interface Recurring extends RecurringSeries {
  direction: 'in' | 'out'
  cadence: 'monthly'
  last_date: string
  next_date: string
}

export interface IdleBalance {
  min_balance: number
  days: number
  cushion: number
  idle: number
}

export interface DebtLoad {
  dsti_confirmed: number
  dsti_all: number
  cap: number
  room_payment_confirmed: number
  room_payment_all: number
}

export interface ScoreEstimate {
  points: number
  band: 'strong' | 'fair' | 'weak'
  factors: { key: string; effect: '+' | '-'; value: number }[]
}

export interface HealthScore {
  points: number
  parts: { key: string; points: number; max: number; value: number }[]
}

export interface TaxDuty {
  kind: 'rent_undeclared' | 'tuition_refund' | 'foreign_income'
  amount_base: number
  tax: number
  due: string | null
}

export interface Cashflow {
  days: { date: string; balance: number; events: unknown[] }[]
  gaps: { date: string; short_by: number; cause: string }[]
}

export interface Category {
  id: string
  name: string
  /** A lucide icon name. */
  icon: string
}

export interface ReviewRun {
  id: number
  kind: 'review'
  status: 'running' | 'done' | 'failed' | 'stopped'
  /** The language the review was written in. */
  language?: Lang
  /** 'example': made from the calculators and the rules alone, without the AI. */
  mode?: 'ai' | 'example'
  steps?: RunStep[]
  replay?: boolean
}

export interface Workspace {
  id: number
  kind: WorkspaceKind
  language: Lang
  profile: PersonalProfile | BusinessProfile
  /** The fixed category list, named in the screen's language. */
  categories?: Category[]
  accounts: BankAccount[]
  summary: SpendingSummary | null
  recurring: Recurring[]
  idle: IdleBalance | null
  debt: DebtLoad | null
  score: ScoreEstimate | null
  health: HealthScore | null
  tax: TaxDuty[] | null
  cashflow?: Cashflow | null
  month?: MonthView | null
  /** Month by month, oldest first. */
  months?: MonthRow[]
  obligations: Obligation[]
  offers: Offer[]
  /** Places for money besides a deposit, from the rules file. */
  investments?: InvestOption[]
  proposals: Proposal[]
  actions: Action[]
  mandate: MandateRule[]
  /** The newest review run, or null when none has started. */
  run: ReviewRun | null
}

/** One thing heard or typed ("paid 120 000 for flour"), before the owner confirms it. */
export interface Entry {
  kind: string
  amount: number
  counterparty: string
  category: string
  date: string
  heard?: string
}

export interface Entries {
  transcript: string
  entries: Entry[]
  question?: string | null
}

export interface Sample {
  name: string
  url: string
  persona?: string
  kind?: WorkspaceKind
}

// ---------------------------------------------------------------- calls

async function send<T>(path: string, body: BodyInit, headers?: HeadersInit): Promise<T> {
  const response = await fetch(`/api${path}`, { method: 'POST', body, headers })
  if (!response.ok) {
    let detail: unknown = response.statusText
    try {
      detail = (await response.json()).detail
    } catch {
      // The server sent no JSON; the status text is all we have.
    }
    throw new ApiError(response.status, detail)
  }
  return response.json() as Promise<T>
}

function query(params: Record<string, string | number | undefined>): string {
  const parts = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== '')
    .map(([key, value]) => `${key}=${encodeURIComponent(String(value))}`)
  return parts.length ? `?${parts.join('&')}` : ''
}

export const moneyApi = {
  createWorkspace: (
    body: { kind: WorkspaceKind; language: Lang; persona?: 'sardor' | 'shirin' | 'aziza'; profile?: PersonalProfile | BusinessProfile },
    lang: Lang,
  ) => call<{ id: number }>(`/workspaces?lang=${lang}`, json('POST', body)),
  /** A CSV, XLSX or PDF statement. */
  uploadStatement: (id: string, file: File, lang: Lang) => {
    const form = new FormData()
    form.append('file', file)
    return send<{ added: number; skipped: number; from: string; to: string }>(`/workspaces/${id}/statement?lang=${lang}`, form)
  },
  workspace: (id: string, lang: Lang) => call<Workspace>(`/workspaces/${id}?lang=${lang}`),
  transactions: (id: string, lang: Lang, filter: { limit?: number; offset?: number; category?: string; q?: string } = {}) =>
    call<{ items: Txn[]; total: number }>(`/workspaces/${id}/transactions${query({ lang, ...filter })}`),
  patchTransaction: (id: string, txnId: number, patch: { category?: string; lane?: Lane; same_payer?: boolean }, lang: Lang) =>
    call<{ txn: Txn; changed: number }>(`/workspaces/${id}/transactions/${txnId}?lang=${lang}`, json('PATCH', patch)),
  /** Starts a review. Its events come over the workspace's stream (`useBusinessEvents`). */
  startRun: (id: string, lang: Lang, replay?: boolean) =>
    call<ReviewRun>(`/workspaces/${id}/runs?lang=${lang}`, json('POST', replay === undefined ? { lang } : { lang, replay })),
  /** Skips the show: the review going now drops its pauses and finishes at once. */
  skipRun: (id: string) => call<{ run: ReviewRun | null }>(`/workspaces/${id}/runs/latest/skip`, json('POST', {})),
  latestRun: (id: string) => call<{ run: ReviewRun | null }>(`/workspaces/${id}/runs/latest`),
  /** 409 when the mandate says `never`. */
  approve: (id: string, proposalId: number, lang: Lang, amount?: number) =>
    call<{ action: Action }>(
      `/workspaces/${id}/proposals/${proposalId}/approve?lang=${lang}`,
      json('POST', amount === undefined ? {} : { amount }),
    ),
  decline: (id: string, proposalId: number, lang: Lang) =>
    call<unknown>(`/workspaces/${id}/proposals/${proposalId}/decline?lang=${lang}`, json('POST', {})),
  undo: (id: string, actionId: number, lang: Lang) =>
    call<unknown>(`/workspaces/${id}/actions/${actionId}/undo?lang=${lang}`, json('POST', {})),
  setMandate: (id: string, rules: MandateRule[], lang: Lang) =>
    call<{ rules: MandateRule[] }>(`/workspaces/${id}/mandate?lang=${lang}`, json('PUT', { rules })),
  /** What the owner typed, read into entries to confirm. */
  addEntries: (id: string, text: string, lang: Lang) =>
    call<Entries>(`/workspaces/${id}/entries?lang=${lang}`, json('POST', { text })),
  /** The same from a recording. */
  addVoiceEntries: (id: string, audio: Blob, lang: Lang) =>
    send<Entries>(`/workspaces/${id}/entries/voice?lang=${lang}`, audio, { 'Content-Type': audio.type || 'audio/webm' }),
  confirmEntries: (id: string, entries: Entry[], lang: Lang) =>
    call<{ txns?: Txn[]; obligations?: Obligation[] }>(`/workspaces/${id}/entries/confirm?lang=${lang}`, json('POST', { entries })),
  /** The sample statements a visitor can download. */
  samples: (lang: Lang) => call<{ samples: Sample[] }>(`/money/samples?lang=${lang}`),
}
