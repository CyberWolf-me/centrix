// Well-known merchants by the name a statement gives them, so a row can show the company's logo
// (web/public/brands/<key>.png, fetched once by web/scripts/fetch_brands.py). The first match
// wins, so the narrower names come before the wider ones (Yandex Go before Yandex).

const BRANDS: [key: string, test: RegExp][] = [
  ['yandex-go', /yandex\s*(go|taxi)|яндекс\s*(go|го|такси)/],
  ['yandex-eats', /yandex\s*(eats|eda|lavka)|яндекс\s*(еда|лавка)/],
  ['yandex-plus', /yandex\s*(plus|music)|яндекс\s*(плюс|музыка)|kinopoisk|кинопоиск/],
  ['yandex', /yandex|яндекс/],
  ['mytaxi', /my\s*taxi/],
  ['express24', /express\s*24/],
  ['uzum', /uzum|узум/],
  ['wildberries', /wildberries|вайлдберриз/],
  ['ozon', /\bozon\b|озон/],
  ['aliexpress', /aliexpress|алиэкспресс/],
  ['amazon', /\bamazon\b/],
  ['korzinka', /korzinka|корзинка/],
  ['makro', /\bmakro\b|макро/],
  ['havas', /\bhavas\b|хавас/],
  ['carrefour', /carrefour/],
  ['texnomart', /texnomart|техномарт/],
  ['mediapark', /mediapark|медиапарк/],
  ['evos', /\bevos\b|эвос/],
  ['safia', /\bsafia\b|сафия/],
  ['oqtepa', /oqtepa|октепа/],
  ['maxway', /max\s*way/],
  ['kfc', /\bkfc\b/],
  ['lesailes', /les\s*ailes/],
  ['feedup', /feed\s*up/],
  ['bellissimo', /bellissimo/],
  ['payme', /payme|пейми/],
  ['click', /\bclick\b|\bклик\b/],
  ['alif', /\balif\b|алиф/],
  ['kapitalbank', /kapital\s*bank|капитал\s*банк/],
  ['tbc', /\btbc/],
  ['hamkorbank', /hamkor|хамкор/],
  ['davrbank', /davr\s*bank|давр\s*банк/],
  ['nbu', /\bnbu\b|milliy\s*bank|национальн\S*\s*банк/],
  ['anorbank', /anor\s*bank|анор\s*банк/],
  ['ipakyuli', /ipak\s*y[o'‘’`ʻu]+l|ипак\s*й/],
  ['uzcard', /uzcard|узкард/],
  ['humo', /\bhumo\b|хумо/],
  ['cbu', /\bcbu\b/],
  ['soliq', /\bsoliq\b/],
  ['stat', /\bstat uz\b/],
  ['mygov', /\bmy gov\b/],
  ['bankuz', /\bbank uz\b/],
  ['beeline', /beeline|билайн/],
  ['ucell', /\bucell\b/],
  ['uztelecom', /uztelecom|uzmobile|uzonline|узтелеком/],
  ['mobiuz', /mobiuz|мобиуз/],
  ['humans', /\bhumans\b/],
  ['itv', /\bitv\b/],
  ['netflix', /netflix/],
  ['spotify', /spotify/],
  ['youtube', /youtube|ютуб/],
  ['telegram', /telegram|телеграм/],
  ['instagram', /instagram/],
  ['facebook', /facebook|\bmeta\b/],
  ['tiktok', /tik\s*tok/],
  ['openai', /openai|chatgpt/],
  ['steam', /\bsteam/],
  ['playstation', /playstation|\bpsn\b/],
  ['microsoft', /microsoft|\bxbox\b/],
  ['apple', /\bapple\b|itunes|app\s*store|icloud/],
  ['google', /google/],
  ['booking', /\bbooking\b/],
  ['airbnb', /airbnb/],
  ['uzairways', /uzairways|uzbekistan\s*airways/],
]

/** Stores and ways to pay: they give way to the company the money went to. */
const THROUGH = new Set(['google', 'apple', 'payme', 'click', 'uzcard', 'humo'])

/** The logo key for a merchant's name, or null when it is not one we know. */
export function brandOf(name: string | null | undefined): string | null {
  if (!name) return null
  const text = name.toLowerCase().replace(/[._*#/\\|-]+/g, ' ')
  // Of several companies in one name, the one named first wins ("Cancel Netflix: Yandex Plus has
  // films too" is about Netflix), and a store or a way to pay loses to what was bought through
  // it ("Google *YouTube", "Payme: Beeline", "from Uzcard to Kapitalbank").
  let best: { key: string; at: number; through: boolean } | null = null
  for (const [key, test] of BRANDS) {
    const at = text.search(test)
    if (at < 0) continue
    const through = THROUGH.has(key)
    if (!best || (best.through && !through) || (best.through === through && at < best.at)) best = { key, at, through }
  }
  return best?.key ?? null
}

/** The logo key for a suggestion or an action: the company its parameters or its title name. */
export function brandIn(item: { title?: string; params?: Record<string, unknown>; action?: { params?: Record<string, unknown> } }): string {
  const params = item.params ?? item.action?.params ?? {}
  const words = Object.values(params).filter((value): value is string => typeof value === 'string')
  return [item.title ?? '', ...words].join(' ')
}

export function brandLogo(key: string): string {
  return `${import.meta.env.BASE_URL}brands/${key}.png`
}
