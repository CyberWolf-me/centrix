// How the money screens write dates, calculator figures and time left.

import i18n from 'i18next'
import type { Lang } from './api'
import type { LabelledFigure } from './events'
import { money, number, percent } from './format'

/** "2026-09-05" -> "05.09": a statement's day. */
export function dayMonth(iso: string): string {
  const [, month, day] = iso.slice(0, 10).split('-')
  return day && month ? `${day}.${month}` : iso
}

/** "2026-11-18" -> "18.11.2026". */
export function fullDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split('-')
  return day && month && year ? `${day}.${month}.${year}` : iso
}

/** Whether a text can sit in a sentence in `lang` without reading as another language:
 * Cyrillic belongs to Russian only (Latin brand names are at home everywhere). */
export function fits(text: string, lang: Lang): boolean {
  return lang === 'ru' || !/[\u0400-\u04ff]/.test(text)
}

/** A product's own name where it fits the language, else what it is ("Deposit", "Loan"). */
export function productName(offer: { name: string; kind: string }, lang: Lang): string {
  return offer.name && fits(offer.name, lang) ? offer.name : i18n.t(`money.kind.${offer.kind}`, { defaultValue: '' })
}

/** A rate as a page would write it: 20%, 20,5%. */
export function rate(value: number): string {
  return `${number(value, Number.isInteger(value) ? 0 : 1)}%`
}

/** A calculator's figure by its unit: so'm in full, a share as a percentage, days and months in words. */
export function figureText(figure: LabelledFigure, lang: Lang): string {
  const n = number(figure.value, Number.isInteger(figure.value) ? 0 : 1)
  switch (figure.unit) {
    case 'som':
      return money(figure.value, lang)
    case 'share':
      return percent(figure.value, 1)
    case 'percent':
      return rate(figure.value)
    case 'days':
    case 'months':
    case 'points':
      return i18n.t(`money.unit.${figure.unit}`, { n })
    default:
      return figure.unit && figure.unit !== 'count' ? `${n} ${figure.unit}` : n
  }
}

/** ms as m:ss, for a countdown. */
export function clock(ms: number): string {
  const s = Math.max(0, Math.ceil(ms / 1000))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** A percentage as its source writes it: 14%, 6,5%, 11,62%. */
export function pct(value: number): string {
  const digits = Number.isInteger(value) ? 0 : Math.abs(value * 10 - Math.round(value * 10)) < 1e-6 ? 1 : 2
  return `${number(value, digits)}%`
}

/** A change with its sign: +7%, −14,6%. */
export function signed(value: number): string {
  return `${value < 0 ? '−' : '+'}${pct(Math.abs(value))}`
}
