// Three languages, Uzbek first. Every locales/*.ts file exports `{ key: [uzbek, russian, english] }`;
// the server adds its own wording for taxes, loans and risks, so both sides say the same thing.

import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import { api, type Lang } from './api'
import { setNumberLanguage, tidy } from './format'

/** English is the third element; a file that has not got it yet falls back to Uzbek. */
type Pairs = Record<string, [string, string, string] | [string, string]>

/** Each language as it names itself, and the short form for narrow bars. */
export const LANGUAGES = [
  ['uz', 'O‘zbekcha', 'O‘z'],
  ['ru', 'Русский', 'Ру'],
  ['en', 'English', 'En'],
] as const

export const LANGS: readonly Lang[] = LANGUAGES.map(([code]) => code)

const files = import.meta.glob<{ default: Pairs }>('../locales/*.ts', { eager: true })
const resources: Record<Lang, Record<string, string>> = { uz: {}, ru: {}, en: {} }
for (const file of Object.values(files)) {
  for (const [key, words] of Object.entries(file.default)) {
    const [uz, ru, en] = words as [string, string, string?]
    resources.uz[key] = uz
    resources.ru[key] = ru ?? uz
    // Left out when missing, so i18next falls back to Uzbek (or the server's English).
    if (en !== undefined) resources.en[key] = en
  }
}

const STORAGE_KEY = 'lang'

function isLang(value: unknown): value is Lang {
  return value === 'uz' || value === 'ru' || value === 'en'
}

function initialLang(): Lang {
  // A link may name the language: /w/12/run?lng=ru.
  const asked = new URLSearchParams(window.location.search).get('lng')
  if (isLang(asked)) return asked
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (isLang(saved)) return saved
  } catch {
    // Private windows may refuse storage; the default language is fine.
  }
  return 'uz'
}

const first = initialLang()
setNumberLanguage(first)

void i18n.use(initReactI18next).init({
  resources: {
    uz: { translation: resources.uz },
    ru: { translation: resources.ru },
    en: { translation: resources.en },
  },
  lng: first,
  fallbackLng: 'uz',
  supportedLngs: [...LANGS],
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false, prefix: '{', suffix: '}' },
  returnNull: false,
  // English needs no counter word ("41.9", not "41.9 ta"): an empty entry means "nothing".
  returnEmptyString: true,
})

document.documentElement.lang = i18n.language

i18n.on('languageChanged', (lang) => {
  setNumberLanguage(lang)
  document.documentElement.lang = lang
  try {
    localStorage.setItem(STORAGE_KEY, lang)
  } catch {
    // Nothing to do: the choice simply lasts for this visit.
  }
})

/** The server's own strings; ours win where both define a key. A missing bundle falls back to Uzbek. */
export async function loadServerStrings(): Promise<void> {
  const strings = await api.strings()
  for (const lang of LANGS) {
    const bundle = strings[lang]
    if (!bundle) continue
    const words = Object.fromEntries(
      Object.entries(bundle).map(([key, text]) => [key, lang === 'uz' ? tidy(text) : text]),
    )
    i18n.addResourceBundle(lang, 'translation', words, true, false)
  }
  // Tell mounted components that new words have arrived.
  await i18n.changeLanguage(i18n.language)
}

export function useLang(): Lang {
  const lang = i18n.language
  return isLang(lang) ? lang : 'uz'
}

export default i18n
