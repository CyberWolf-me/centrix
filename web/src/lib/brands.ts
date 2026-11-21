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
  ['kfc', /\bkfc\b/],
  ['lesailes', /les\s*ailes/],
  ['feedup', /feed\s*up/],
  ['bellissimo', /bellissimo/],
  ['payme', /payme|пейми/],
  ['click', /\bclick\b|\bклик\b/],
  ['uzcard', /uzcard|узкард/],
  ['alif', /\balif\b|алиф/],
  ['kapitalbank', /kapital\s*bank|капитал\s*банк/],
  ['tbc', /\btbc\b/],
  ['hamkorbank', /hamkor|хамкор/],
  ['davrbank', /davr\s*bank|давр\s*банк/],
  ['beeline', /beeline|билайн/],
  ['ucell', /\bucell\b/],
  ['uztelecom', /uztelecom|uzmobile|uzonline|узтелеком/],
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

/** The logo key for a merchant's name, or null when it is not one we know. */
export function brandOf(name: string | null | undefined): string | null {
  if (!name) return null
  const text = name.toLowerCase().replace(/[._*#/\\|-]+/g, ' ')
  for (const [key, test] of BRANDS) if (test.test(text)) return key
  return null
}

export function brandLogo(key: string): string {
  return `${import.meta.env.BASE_URL}brands/${key}.png`
}
