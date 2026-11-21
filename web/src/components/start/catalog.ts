// The kinds of business grouped for the pickers, and finding a place by what someone typed.

import { pick, type BusinessType, type Lang, type Names, type Region } from '@/lib/api'
import { TASHKENT } from './sample'

export type Category = 'food' | 'shops' | 'services'

const GROUP: Record<string, Category> = {
  bakery: 'food',
  cafe: 'food',
  canteen: 'food',
  coffee_to_go: 'food',
  fast_food: 'food',
  grocery: 'shops',
  pharmacy: 'shops',
  phone_shop: 'shops',
  stationery_copy: 'shops',
  barber_beauty: 'services',
  car_wash: 'services',
  kids_club: 'services',
}

export const CATEGORIES: Category[] = ['food', 'shops', 'services']

/** A kind the list does not know yet goes with the services. */
export function categoryOf(type: string): Category {
  return GROUP[type] ?? 'services'
}

export function byName(types: BusinessType[], lang: Lang): BusinessType[] {
  return [...types].sort((a, b) => pick(a.names, lang).localeCompare(pick(b.names, lang), lang))
}

export interface PlaceHit {
  region: string
  district: string
  names: Names
  /** Tashkent districts first: they have the map. */
  city: boolean
}

const fold = (text: string) =>
  text
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[‘’'`ʻʼ]/g, '')
    .replace(/\b(tumani|shahri|viloyati|district|region|city)\b/g, '')
    .replace(/\s+/g, ' ')
    .trim()

/** Districts and regions whose name in any language contains what was typed. */
export function findPlaces(query: string, regions: Region[], limit = 7): PlaceHit[] {
  const q = fold(query)
  if (q.length < 2) return []
  const hits: (PlaceHit & { score: number })[] = []
  const score = (names: Names) => {
    let best = -1
    for (const text of Object.values(names)) {
      if (!text) continue
      const f = fold(text)
      const at = f.indexOf(q)
      if (at === 0) best = Math.max(best, 2)
      else if (at > 0) best = Math.max(best, 1)
    }
    return best
  }
  for (const region of regions) {
    for (const district of region.districts) {
      const s = score(district.names)
      if (s >= 0) {
        hits.push({ region: region.code, district: district.code, names: district.names, city: region.code === TASHKENT, score: s + (region.code === TASHKENT ? 1 : 0) })
      }
    }
    const s = score(region.names)
    if (s >= 0) hits.push({ region: region.code, district: 'all', names: region.names, city: false, score: s + 0.5 })
  }
  return hits.sort((a, b) => b.score - a.score).slice(0, limit)
}

/** The short name of a place: "Chilonzor", not "Chilonzor tumani". */
export function shortName(names: Names | undefined, lang: Lang): string {
  const text = pick(names, lang)
  return text.replace(/\s+(tumani|district|район)$/i, '').replace(/^город\s+/i, '')
}
