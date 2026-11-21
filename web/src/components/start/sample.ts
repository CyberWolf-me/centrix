// What the start screen sends to the server: the worked example, and how the owner's
// answers become a business draft. Shared by the landing page and the sign-up flow.

import {
  api,
  pick,
  type BusinessDraft,
  type BusinessType,
  type CustomKind,
  type FigureName,
  type Lang,
  type LatLon,
  type Region,
} from '@/lib/api'

export const TASHKENT = '1726'
export const CHILONZOR = '1726294'

/** Dilnoza's café in Chilonzor: the worked example used throughout the project. */
export const SAMPLE = {
  type: 'cafe',
  region: TASHKENT,
  district: CHILONZOR,
  check: 60_000,
  customers: 80,
  own: 150,
  loan: 200,
  point: { lat: 41.2756, lon: 69.2034 } satisfies LatLon,
  extras: {
    legal_form: 'mchj' as const,
    assumptions: {
      tax_regime: 'turnover_tax',
      cogs_share: 0.35,
      monthly_payroll: 30_000_000,
      employees: 5,
      monthly_rent: 24_000_000,
      monthly_other_costs: 6_000_000,
      loan: { annual_rate: 0.24 },
    },
  },
}

export type Extras = typeof SAMPLE.extras

export interface Answers {
  type: string
  region: string
  /** A district code, or 'all' for the whole region. */
  district: string
  /** Average check, so‘m. */
  check: number
  customers: number
  /** Millions of so‘m. */
  own: number
  /** Millions of so‘m. */
  loan: number
  /**
   * What it costs to start, millions of so‘m. Without it the server takes own + loan (the
   * worked example sends none, so its figures never change).
   */
  cost?: number
  /** Rent a month in so‘m, when the owner said it (by voice); else the type's typical rent. */
  rent?: number
  extras: Extras | null
  /** type 'custom': the kind the owner named ("Something else"). */
  custom?: CustomKind | null
  /** Custom kinds: the figures the owner left to Centrix ("I don't know"). */
  findOut?: FigureName[]
}

/** The kind's name: ours from the list, or the one the owner named. */
export function typeNameOf(answers: Answers, types: BusinessType[], lang: Lang): string {
  if (answers.custom) return pick(answers.custom.names, lang)
  const names = types.find((item) => item.key === answers.type)?.names
  return names ? pick(names, lang) : answers.type
}

export const SAMPLE_ANSWERS: Answers = {
  type: SAMPLE.type,
  region: SAMPLE.region,
  district: SAMPLE.district,
  check: SAMPLE.check,
  customers: SAMPLE.customers,
  own: SAMPLE.own,
  loan: SAMPLE.loan,
  extras: SAMPLE.extras,
}

/** The answers in the server's shape. Bad and good days are a fixed spread around the expected one. */
export function toDraft(answers: Answers, lang: Lang, regions: Region[], types: BusinessType[]): BusinessDraft {
  const region = regions.find((r) => r.code === answers.region)
  const district = region?.districts.find((d) => d.code === answers.district)
  const typeName = typeNameOf(answers, types, lang)
  const place = pick(district?.names ?? region?.names, lang)
  const { check, customers, own, loan, cost, rent, extras, custom } = answers
  // A figure left to Centrix is not sent: the server starts from its rough profile.
  const findOut = custom ? (answers.findOut ?? []) : []
  const days =
    customers > 0 && !findOut.includes('customers_per_day')
      ? {
          customers_per_day: {
            bad: Math.max(1, Math.round(customers * 0.56)),
            expected: customers,
            good: Math.round(customers * 1.375),
          },
        }
      : {}
  return {
    business_type: custom ? 'custom' : answers.type,
    ...(custom ? { custom, find_out: findOut } : {}),
    language: lang,
    stage: 'new',
    description: [typeName, place].filter(Boolean).join(', '),
    region: region?.names.uz,
    district: district?.names.uz,
    legal_form: extras?.legal_form,
    own_funds: own * 1e6,
    loan_amount: loan * 1e6,
    collateral_value: Math.round(loan * 1.25) * 1e6,
    overrides: {
      assumptions: {
        ...extras?.assumptions,
        ...(rent ? { monthly_rent: rent } : {}),
        ...(cost && !findOut.includes('startup_cost') ? { startup_costs: [{ item: 'startup_total', amount: Math.round(cost * 1e6) }] } : {}),
        ...(check > 0 && !findOut.includes('avg_check') ? { avg_check: check } : {}),
        ...days,
      },
    },
  }
}

/** The worked example exactly as the scripts create it, so the demo is the same everywhere. */
export const SAMPLE_DRAFT: BusinessDraft = {
  business_type: 'cafe',
  description: 'Kafe, Chilonzor tumani',
  region: 'Toshkent shahri',
  district: 'Chilonzor tumani',
  legal_form: 'mchj',
  own_funds: 150_000_000,
  loan_amount: 200_000_000,
  collateral_value: 250_000_000,
  overrides: {
    assumptions: {
      ...SAMPLE.extras.assumptions,
      avg_check: 60_000,
      customers_per_day: { bad: 45, expected: 80, good: 110 },
    },
  },
}

/**
 * Creates the business, saves its spot when there is one, starts the plan and answers with its id.
 * A spot the server will not take (outside the map) is not worth stopping for: the owner can
 * set it later on the location page.
 */
export async function launch(draft: BusinessDraft, point: LatLon | null, lang: Lang): Promise<string> {
  const view = await api.createBusiness({ ...draft, language: lang })
  const id = view.business.id
  if (point) {
    try {
      await api.setPoint(id, point, lang, 500)
    } catch {
      // Saved without a point; the location page asks for it.
    }
  }
  await api.startRun(id, lang)
  return id
}

/** Whether a point lies inside a ring of [lon, lat] pairs. */
export function insideArea(point: LatLon, ring: [number, number][]): boolean {
  if (ring.length < 3) return true
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]
    const [xj, yj] = ring[j]
    if (yi > point.lat !== yj > point.lat && point.lon < ((xj - xi) * (point.lat - yi)) / (yj - yi) + xi) {
      inside = !inside
    }
  }
  return inside
}
