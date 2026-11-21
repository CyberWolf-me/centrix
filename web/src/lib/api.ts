// The server's shapes, and the few calls the app makes.

export type Lang = 'uz' | 'ru' | 'en'

/** A name the server writes in each language. English may be missing; Uzbek is always there. */
export type Names = { uz: string; ru: string; en?: string }

/** The name in `lang`, or the Uzbek one when the server has no wording for it. */
export function pick(names: Partial<Record<Lang, string>> | null | undefined, lang: Lang): string {
  if (!names) return ''
  return names[lang] || names.uz || names.ru || ''
}
export type LegalForm = 'yatt' | 'mchj'
export type ScenarioName = 'bad' | 'expected' | 'good'

export interface BusinessType {
  key: string
  names: Names
  activity: string
  avg_check: number
  customers_per_day: number
  startup_cost: { low: number; high: number; source: string } | null
}

/** The figures an owner may leave to Centrix ("I don't know") for a kind they named. */
export type FigureName = 'avg_check' | 'customers_per_day' | 'startup_cost'

/** Where one figure comes from: the owner, research (a recorded fact) or the rough profile. */
export interface FigureSource {
  source: 'owner' | 'research' | 'rough'
  fact_id?: number | null
  url?: string | null
  title?: string | null
  label?: string | null
}

/**
 * A kind of business the owner named ("private clinic"), as POST /meta/classify-business
 * describes it: names, activity, map categories, notes to check. Never figures.
 */
export interface CustomKind {
  text: string
  names: Names & { en: string }
  activity: 'catering' | 'trade' | 'services'
  competitors: string[]
  complements: string[]
  /** Short facts to check (a licence...), in each language. */
  notes: Record<Lang, string>[]
  /** The most similar of our types, for nothing numeric. */
  closest: string | null
  /** On a saved business: where each figure comes from. */
  figures?: Partial<Record<FigureName, FigureSource>>
}

export interface Classified {
  ok: boolean
  /** Why it was turned away: 'harmful' or 'nonsense'. */
  reason?: 'harmful' | 'nonsense'
  /** It is one of our types: its key. */
  same?: string | null
  profile?: CustomKind
  /** Centrix's line about it, in each language. */
  say: Record<Lang, string>
}

/** One of our type keys, or a kind the owner named (sent with its map categories). */
export type TypeRef = string | CustomKind

function typeQuery(type: TypeRef): string {
  if (typeof type === 'string') return `type=${encodeURIComponent(type)}`
  const list = (keys: string[]) => encodeURIComponent(keys.join(','))
  return `type=custom&competitors=${list(type.competitors)}&complements=${list(type.complements)}`
}

export interface Loan {
  amount: number
  annual_rate: number
  term_months: number
  grace_months: number
  method: 'annuity' | 'differentiated'
}

export interface Assumptions {
  legal_form: LegalForm
  activity: string
  on_date: string
  tax_regime: string
  avg_check: number
  customers_per_day: Record<ScenarioName, number>
  open_days_per_month: number
  cogs_share: number
  monthly_payroll: number
  employees: number
  monthly_rent: number
  monthly_other_costs: number
  startup_costs: { item: string; amount: number }[]
  own_funds: number
  loan: Loan | null
}

export interface Inputs {
  assumptions: Assumptions
  business_age_months: number
  collateral_value: number
  loan_purpose: string
  audiences: string[]
}

export interface Scenario {
  name: ScenarioName
  customers_per_day: number
  tax_regime: string
  sales: number
  cost_of_goods: number
  payroll: number
  rent_and_other: number
  taxes: number
  profit_before_loan: number
  loan_payment: number
  profit_after_loan: number
  payment_cover: number | null
  annual_sales: number
  annual_taxes: number
}

export interface Coded {
  code: string
  params: Record<string, number | string>
}

export interface ScheduleRow {
  month: number
  payment: number
  interest: number
  principal: number
  balance: number
}

export interface LoanSchedule extends Loan {
  rows: ScheduleRow[]
  total_paid: number
  total_interest: number
  max_payment: number
  grace_payment: number
  effective_annual_rate: number
}

export interface Model {
  scenarios: Scenario[]
  break_even_customers_per_day: number | null
  break_even_with_loan_customers_per_day: number | null
  funding: {
    startup_total: number
    own_funds: number
    loan_amount: number
    gap: number
    own_share: number
  }
  loan_schedule: LoanSchedule | null
  payback_months: number | null
  warnings: Coded[]
}

export interface Regime {
  regime: string
  available: boolean
  unavailable_reasons: Coded[]
  lines: { code: string; amount: number }[]
  total: number
  notes: Coded[]
}

export interface TaxComparison {
  /** The date of the rules file the figures were worked out from. */
  rules_version: string
  bhm: number
  turnover_ceiling_reading_a: number
  turnover_ceiling_reading_b: number
  regimes: Regime[]
  cheapest: string | null
  warnings: Coded[]
  pit_withheld_from_wages: number
}

export interface LoanCheck {
  code: string
  status: 'pass' | 'fail' | 'unknown'
  params: Record<string, number | string>
}

export interface LoanProduct {
  product_id: string
  bank: string
  product: string
  state_programme: boolean
  verified: string
  source_url: string | null
  note: string | null
  eligible: boolean
  checks: LoanCheck[]
  rate_min: number | null
  rate_max: number | null
  payment_at_rate_min: number | null
  payment_at_rate_max: number | null
  total_interest_at_rate_max: number | null
}

export interface Needed {
  startup_total: number
  own_funds: number
  loan_amount: number
  gap: number
  /** Own money covers the whole start. */
  enough: boolean
  /** The terms a loan for the gap starts from. */
  annual_rate: number
  term_months: number
}

export interface Results {
  model: Model
  tax: Record<LegalForm, TaxComparison>
  /**
   * The banks for the owner's loan. With no loan but a funding gap, the banks for the gap
   * (`for_gap`, `gap`): options only, the profit has no loan payment. Null when neither.
   */
  loans: {
    rules_version: string
    typical_collateral_needed: number
    typical_min_own_share: number
    results: LoanProduct[]
    for_gap?: boolean
    gap?: number
  } | null
  /** What it takes to start against the owner's money; missing on results saved before it existed. */
  needed?: Needed
  benchmark: {
    confidence: string
    source: string
    /** A kind the owner named: the rough average of similar types Centrix knows. */
    rough?: boolean
    customers_per_day: [number, number, number]
    avg_check: [number, number, number]
    startup_cost: { low: number; high: number; source: string } | null
  }
}

export interface Business {
  id: string
  created_at: string
  language: Lang
  description: string
  business_type: string
  /** The kind's name in each language, ours or the one the owner named. */
  type_names?: Names | null
  /** business_type 'custom': the kind the owner named. */
  custom?: CustomKind | null
  stage: 'new' | 'existing'
  region: string | null
  district: string | null
  /** "District, region" in each language; the owner's own words when the place is not recognised. */
  place: Names
  /** The owner's spot on the map, when chosen. */
  lat: number | null
  lon: number | null
}

export interface BusinessView {
  business: Business
  inputs_version: number
  inputs_source: 'defaults' | 'owner' | 'advisor'
  inputs: Inputs
  results: Results
}

export interface Preview {
  inputs: Inputs
  results: Results
}

export interface BusinessDraft {
  business_type: string
  description?: string
  language?: Lang
  stage?: 'new' | 'existing'
  region?: string
  district?: string
  legal_form?: LegalForm
  own_funds?: number
  loan_amount?: number
  collateral_value?: number
  overrides?: { assumptions?: Record<string, unknown> }
  /** business_type 'custom': the kind the owner named. */
  custom?: CustomKind
  /** Figures the owner left to Centrix ("I don't know"). */
  find_out?: FigureName[]
}

export type Block =
  | { type: 'text'; text: string }
  | { type: 'notice'; level: 'info' | 'warning' | 'danger'; text: string }
  | { type: 'kv'; title: string | null; items: [string, string][] }
  | {
      type: 'table'
      title: string | null
      columns: string[]
      rows: string[][]
      text_columns: number[]
    }
  | { type: 'quote'; title: string | null; text: string }
  | { type: 'list'; title?: string | null; items: string[] }

export interface PlanSection {
  id: string
  number: number
  title: string
  blocks: Block[]
  narrative: {
    markdown: string
    author: 'agent' | 'owner'
    input_version: number
    stale: boolean
  } | null
}

export interface Fact {
  label: string
  value: number
  unit: string
  source_url: string
  source_title: string | null
}

export interface Plan {
  business_id: string
  language: Lang
  title: string
  business_type: string
  place: string
  date: string
  inputs_version: number
  sections: PlanSection[]
  facts: Fact[]
}

export interface Indicator {
  key: 'population' | 'wages' | 'retail' | 'catering' | 'businesses'
  label: string
  value: number
  value_full: number
  period: string
  previous: { value: number; period: string } | null
  unit: string
  unit_full: string
  period_note: string
  level: 'district' | 'region'
  source_url: string
  source_title: string
  source_updated: string | null
  stale: boolean
}

export interface Market {
  available: boolean
  region?: { code: string; name: string }
  district?: { code: string; name: string } | null
  indicators: Indicator[]
  missing: string[]
  fetched_at?: string | null
}

export interface SitePlace {
  /** Null when the map has no name for it: counted, shown as unnamed. */
  name: string | null
  category: string
  category_name: string
  chain: boolean
  brand: string | null
  distance_m: number
  lat: number
  lon: number
  sources: string[]
  /** Competitors only: the shape of its category on the map. */
  shape?: MapShape
}

export interface SiteCategory {
  key: string
  name: string
  count: number
  /** Competitor categories only: how the map draws them. */
  shape?: MapShape
}

export type MapShape = 'circle' | 'square' | 'triangle' | 'diamond'

export interface SiteAnchor {
  kind: string
  letter: string
  kind_name: string
  name: string | null
  distance_m: number
  lat: number
  lon: number
}

export interface SiteAnchors {
  count: number
  kinds: { key: string; letter: string; name: string; count: number }[]
  items: SiteAnchor[]
}

export interface SiteHexes {
  /** Centre to corner, metres; flat-top hexagons on a plane anchored at `origin`. */
  size_m: number
  origin: [number, number]
  radius_m: number
  max: number
  /** [lat, lon, people] per hexagon. */
  cells: [number, number, number][]
}

export interface SiteSource {
  id: string
  title: string
  licence: string | null
  url: string
  credit: string
  date: string | null
  release: string | null
}

export interface LatLon {
  lat: number
  lon: number
}

/** The owner's spot and what is around it. Counts are minimums; residents an estimate. */
export interface Site {
  status: 'ok' | 'no_point' | 'outside' | 'no_data'
  /** Whether the map data files are on the server. */
  available: boolean
  covered: boolean | null
  point: LatLon | null
  /** Where the map opens: the point, else the district's middle, else the city's. */
  start: (LatLon & { from: 'point' | 'district' | 'city' }) | null
  /** West, south, east, north of the covered area. */
  bounds: [number, number, number, number] | null
  radius: number
  radii: number[]
  business_type: string
  /** False for a kind the open map has no competitor category for: nothing to count. */
  competitors_countable?: boolean
  competitors: {
    count: number
    minimum: true
    named: number
    unnamed: number
    chains: number
    headline: string
    categories: SiteCategory[]
    items: SitePlace[]
  } | null
  complements: {
    count: number
    minimum: true
    headline: string
    categories: SiteCategory[]
    nearest: SitePlace[]
  } | null
  residents: { count: number; approximate: true; headline: string; reference_date: string | null } | null
  /** Places that bring people past a shop (letter badges on the map). */
  anchors?: SiteAnchors | null
  /** Residents per hexagon around the point, for the map's heat field (an estimate). */
  hexes?: SiteHexes | null
  /** The walking rings: metres per minute and the minutes drawn. */
  walk?: { metres_per_minute: number; minutes: number[] } | null
  sources: SiteSource[]
  attribution: string
  data_date: string | null
  caveats: { code: string; text: string }[]
}

export interface Run {
  id: number
  kind: 'plan' | 'chat'
  mode: 'ai' | 'example'
  status: 'running' | 'done' | 'failed' | 'stopped'
  language: Lang
  detail: string
  /** A replay of a recorded real run (the worked example). */
  replay?: boolean
  cost_usd: number | null
  started_at: string
}

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  /** The numbers in the reply that no calculator or source produced. */
  unverified: string[]
}

export interface Region {
  code: string
  names: Names
  districts: { code: string; names: Names }[]
}

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : `request failed (${status})`)
    this.status = status
    this.detail = detail
  }
}

export async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
  })
  if (!response.ok) {
    let detail: unknown = response.statusText
    try {
      detail = (await response.json()).detail
    } catch {
      // The server sent no JSON; the status text is all we have.
    }
    throw new ApiError(response.status, detail)
  }
  // 204: done, with nothing to send back.
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
})

export const api = {
  businessTypes: () => call<{ types: BusinessType[] }>('/meta/business-types'),
  /** A kind of business the owner typed or said: one model call, cached on the server. */
  classifyBusiness: (text: string, lang: Lang) =>
    call<Classified>('/meta/classify-business', json('POST', { text, lang })),
  status: () => call<{ ai_available: boolean }>('/meta/status'),
  places: () => call<{ regions: Region[] }>('/meta/places'),
  strings: () => call<Partial<Record<Lang, Record<string, string>>>>('/meta/strings'),
  preview: (draft: BusinessDraft, signal?: AbortSignal) =>
    call<Preview>('/preview', { ...json('POST', draft), signal }),
  createBusiness: (draft: BusinessDraft) => call<BusinessView>('/businesses', json('POST', draft)),
  business: (id: string) => call<BusinessView>(`/businesses/${id}`),
  deleteBusiness: (id: string) => call<void>(`/businesses/${id}`, { method: 'DELETE' }),
  patchInputs: (id: string, patch: unknown) =>
    call<BusinessView>(`/businesses/${id}/inputs`, json('PATCH', patch)),
  plan: (id: string, lang: Lang) => call<Plan>(`/businesses/${id}/plan?lang=${lang}`),
  market: (id: string, lang: Lang) => call<Market>(`/businesses/${id}/market?lang=${lang}`),
  site: (id: string, lang: Lang, radius: number) =>
    call<Site>(`/businesses/${id}/site?lang=${lang}&radius=${radius}`),
  setPoint: (id: string, point: LatLon, lang: Lang, radius: number) =>
    call<Site>(`/businesses/${id}/site/point?lang=${lang}&radius=${radius}`, json('PUT', point)),
  /** `replay`: the worked example replays a recorded real run unless this is false. */
  startRun: (id: string, lang: Lang, replay?: boolean) =>
    call<Run>(`/businesses/${id}/runs`, json('POST', replay === undefined ? { lang } : { lang, replay })),
  latestRun: (id: string) => call<{ run: Run | null }>(`/businesses/${id}/runs/latest?kind=plan`),
  chat: (id: string) =>
    call<{ available: boolean; messages: ChatMessage[] }>(`/businesses/${id}/chat`),
  /** `lang` is the interface language, so Centrix answers in it. */
  sendChat: (id: string, text: string, lang: Lang) =>
    call<Run>(`/businesses/${id}/chat`, json('POST', { text, lang })),
  pdfUrl: (id: string, lang: Lang) => `/api/businesses/${id}/plan.pdf?lang=${lang}`,
}

// ---- Start screen: the small map and a first look around a point (nothing is saved).

export interface MapMeta {
  available: boolean
  city: LatLon | null
  /** West, south, east, north of the covered area. */
  bounds: [number, number, number, number] | null
  /** The covered area's outline as [lon, lat] pairs. */
  area: [number, number][]
  /** Where each Tashkent district opens, by its code. */
  districts: (LatLon & { code: string; names?: Names })[]
}

export interface Around {
  available: boolean
  covered: boolean | null
  radius: number
  competitors: { count: number; minimum: true; headline: string } | null
}

/** A place that brings people near a suggested spot, or the nearest metro or bazaar. */
export interface SpotAnchor {
  kind: string
  letter: string
  kind_name: string
  name: string | null
  distance_m: number
}

/** A spot Centrix suggests: the site analysis's own figures at that point (500 m around it). */
export interface SuggestedSpot extends LatLon {
  radius_m: number
  /** People living within radius_m (an estimate, rounded like the site analysis). */
  residents: number
  /** Same-type competitors within radius_m (a minimum, from open maps). */
  competitors: number
  /** Places that bring people within radius_m; `anchors` lists the nearest few. */
  anchor_count: number
  anchors: SpotAnchor[]
  /** The nearest metro station or bazaar (within 3 km). */
  nearest: SpotAnchor | null
  /** City-wide suggestions only: the spot's district, and the K and hub condition it used. */
  district?: { code: string; name: string | null }
  min_anchors?: number
  hub_within_m?: number | null
}

export interface Suggestions {
  available: boolean
  /** 'city': each district's top spot, the best three across Tashkent; 'district': in one district. */
  scope?: 'city' | 'district'
  district: { code: string | null; name: string | null } | null
  /** How the spots are chosen and ordered, in the requested language. */
  rule: string
  /** K: places that bring people within radius_m each spot has at least (after any relaxing). */
  min_anchors: number | null
  /** Metres to a metro or bazaar every spot is within; null when that condition was dropped. */
  hub_within_m: number | null
  spots: SuggestedSpot[]
}

/** What the owner said at the start, as form fields (POST /api/voice/intake). Money is in so'm. */
export interface VoiceFill {
  transcript: string
  language: Lang | null
  fields: Partial<{
    type: string
    region: string
    district: string
    own: number
    loan: number
    check: number
    customers: number
    rent: number
    /** What they said it costs to open, so'm. */
    startup_cost: number
    /** They said they want no loan; `loan` is then 0. */
    no_loan: boolean
    /** A kind of business that is not one of ours, in their words ("private clinic"). */
    custom_text: string
  }>
  /** The words each field was taken from. */
  heard: Record<string, string>
  /** Centrix's confirmation, in the screen's language. */
  say: string
}

/** Sends a recording to be heard and read. Nothing understood still answers (422), with `say`. */
export async function voiceIntake(audio: Blob, lang: Lang, stt: Lang | 'auto' = 'auto'): Promise<VoiceFill> {
  const response = await fetch(`/api/voice/intake?lang=${lang}&stt=${stt}`, {
    method: 'POST',
    headers: { 'Content-Type': audio.type || 'audio/webm' },
    body: audio,
  })
  if (response.ok || response.status === 422) return (await response.json()) as VoiceFill
  throw new ApiError(response.status, response.statusText)
}

export const startApi = {
  mapMeta: () => call<MapMeta>('/meta/map'),
  /**
   * Three spots for an owner without a pin. Nothing is saved. A Tashkent district code gives spots
   * in it; 'all' (or Tashkent city's code) gives the best three across the city, one per district.
   */
  suggest: (type: TypeRef, district: string, lang: Lang, signal?: AbortSignal) =>
    call<Suggestions>(`/meta/suggest?${typeQuery(type)}&district=${encodeURIComponent(district)}&lang=${lang}`, {
      signal,
    }),
  around: (type: TypeRef, point: LatLon, lang: Lang, signal?: AbortSignal) =>
    call<Around>(`/meta/around?${typeQuery(type)}&lat=${point.lat}&lon=${point.lon}&lang=${lang}`, { signal }),
  /** The same, with everything the map draws: pass the answer to `HexMap` as `site`. */
  aroundDetail: (type: TypeRef, point: LatLon, lang: Lang, radius = 500, signal?: AbortSignal) =>
    call<AroundDetail>(
      `/meta/around?${typeQuery(type)}&lat=${point.lat}&lon=${point.lon}&lang=${lang}&radius=${radius}&detail=true`,
      { signal },
    ),
}

export interface AroundDetail {
  available: boolean
  covered: boolean | null
  radius: number
  /** type=custom only: false when the kind has no competitor category on the open map. */
  competitors_countable?: boolean
  point?: LatLon
  competitors: Site['competitors']
  complements?: Site['complements']
  residents?: Site['residents']
  anchors?: Site['anchors']
  hexes?: Site['hexes']
  walk?: Site['walk']
}

/** The newest chat run, so the chat knows whether Centrix is still answering after a reload. */
export const chatApi = {
  latestRun: (id: string) => call<{ run: Run | null }>(`/businesses/${id}/runs/latest?kind=chat`),
}
