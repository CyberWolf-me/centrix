// How figures are written. Every language groups thousands with a no-break space; Uzbek and
// Russian write decimals with a comma, English with a point. The unit words differ too.

import type { Lang } from './api'

const NBSP = ' '

const WORDS: Record<Lang, { som: string; thousand: string; million: string; billion: string; trillion: string }> = {
  uz: { som: 'so‘m', thousand: 'ming', million: 'mln', billion: 'mlrd', trillion: 'trln' },
  ru: { som: 'сум', thousand: 'тыс.', million: 'млн', billion: 'млрд', trillion: 'трлн' },
  en: { som: 'UZS', thousand: 'thousand', million: 'mln', billion: 'bn', trillion: 'trn' },
}

// The decimal mark follows the language on screen. i18n.ts tells us when it changes, so this
// file need not import i18n (which imports this file).
let decimalMark = ','

export function setNumberLanguage(lang: string): void {
  decimalMark = lang === 'en' ? '.' : ','
}

/** Drops a decimal part that is all zeros, whichever mark it uses: "200,00" -> "200". */
function trimZeros(text: string): string {
  return text.replace(/[.,]0+$/, '')
}

export function number(value: number, decimals = 0): string {
  const fixed = Math.abs(value).toFixed(decimals)
  const [whole, fraction] = fixed.split('.')
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP)
  const sign = value < 0 && Number(fixed) !== 0 ? '−' : ''
  return sign + grouped + (fraction ? decimalMark + fraction : '')
}

/** The whole amount: 7 846 571 so'm. */
export function money(value: number, lang: Lang): string {
  return `${number(Math.round(value))}${NBSP}${WORDS[lang].som}`
}

/** A figure cut to its scale, for headlines: { text: "30,7", unit: "mln so'm" }. */
export function compactParts(value: number, lang: Lang): { text: string; unit: string } {
  const words = WORDS[lang]
  const size = Math.abs(value)
  const steps: [number, string][] = [
    [1e12, words.trillion],
    [1e9, words.billion],
    [1e6, words.million],
    [1e3, words.thousand],
  ]
  for (const [scale, word] of steps) {
    if (size >= scale) {
      const scaled = value / scale
      const decimals = Math.abs(scaled) >= 100 ? 0 : Math.abs(scaled) >= 10 ? 1 : 2
      // Drop a decimal part that is all zeros: 200 mln, not 200,00 mln.
      const text = trimZeros(number(scaled, decimals))
      return { text, unit: `${word}${NBSP}${words.som}` }
    }
  }
  return { text: number(Math.round(value)), unit: words.som }
}

export function compact(value: number, lang: Lang): string {
  const { text, unit } = compactParts(value, lang)
  return `${text}${NBSP}${unit}`
}

export function percent(share: number, decimals = 0): string {
  return `${trimZeros(number(share * 100, decimals))}%`
}

export function count(value: number): string {
  return number(value, Number.isInteger(value) ? 0 : 1)
}

/** Reads what a person typed into a money box: "45 000", "45000", "45,5". */
export function parseNumber(text: string): number | null {
  const cleaned = text.replace(/[\s ']/g, '').replace(',', '.')
  if (cleaned === '' || !/^-?\d*\.?\d*$/.test(cleaned)) return null
  const value = Number(cleaned)
  return Number.isFinite(value) ? value : null
}

/**
 * Uzbek Latin writes o‘ and g‘ with a turned comma and the glottal stop with an apostrophe.
 * Text typed with the plain keyboard tick is tidied before it is shown.
 */
export function tidy(text: string): string {
  return text.replace(/([oOgG])'/g, '$1‘').replace(/(\p{L})'(?=\p{L})/gu, '$1’')
}
