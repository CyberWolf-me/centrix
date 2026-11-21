// Dates and rates as the pages write them. Kept apart from lib/format so these two pages
// do not touch a shared file.

import type { TFunction } from 'i18next'
import { money, percent } from '@/lib/format'
import type { Lang } from '@/lib/api'

/** '2026-11-17' -> '17.11.2026'. */
export function shortDate(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}.${m}.${y}`
}

/** Day number within a year as '9-oktabr' / '9 октября'. */
export function dayOfYear(day: number, year: number, t: TFunction): string {
  const date = new Date(Date.UTC(year, 0, 1) + (day - 1) * 86_400_000)
  return t('taxes.date', { d: date.getUTCDate(), m: t(`taxes.month.${date.getUTCMonth() + 1}`) })
}

/** An interest or tax rate: whole percent when exact, otherwise one decimal. */
export function rate(share: number): string {
  const whole = Math.abs(share * 100 - Math.round(share * 100)) < 1e-9
  return percent(share, whole ? 0 : 1)
}

const MONEY_PARAMS = ['profit', 'payment', 'gap', 'ceiling', 'ceiling_a', 'ceiling_b', 'amount']

/** A coded warning from the calculators as a sentence, with its figures written out. */
export function codedText(
  key: string,
  params: Record<string, number | string>,
  t: TFunction,
  lang: Lang,
  year: number,
): string {
  const p: Record<string, string | number> = { ...params }
  for (const name of MONEY_PARAMS) {
    if (typeof p[name] === 'number') p[name] = money(p[name] as number, lang)
  }
  if (typeof p.share === 'number') p.share = percent(p.share)
  if (typeof p.rate === 'number') p.rate = rate(p.rate)
  if (typeof p.day_of_year === 'number') p.date = dayOfYear(p.day_of_year, year, t)
  for (const name of ['from', 'to']) {
    if (typeof p[name] === 'string' && /^\d{4}-\d{2}-\d{2}/.test(p[name] as string)) {
      p[name] = shortDate(p[name] as string)
    }
  }
  return t(key, p)
}
