// The hero: one prompt-like card ("What are you opening, and where?") with Centrix beside it,
// reacting to what the visitor does. "Start research" carries the answers to /start.

import { useQuery } from '@tanstack/react-query'
import { ArrowRight, Check, Coffee, MapPin, Play, Plus, ShoppingBag, Sparkles, Wrench } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { Centrix, CentrixSays, type CentrixMood } from '@/components/brand/centrix'
import { CommandSearch } from '@/components/watermelon/command-search'
import { FluidTabs } from '@/components/watermelon/fluid-tabs'
import { api, pick } from '@/lib/api'
import { tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { byName, CATEGORIES, categoryOf, findPlaces, shortName, type Category, type PlaceHit } from './catalog'
import { useOpenSample, usePulse } from './hooks'
import { TypeIcon } from './type-icon'
import { useVoiceInput } from './use-voice-input'
import { MicPill } from './voice-input'

const CATEGORY_ICON = {
  food: <Coffee className="size-4" />,
  shops: <ShoppingBag className="size-4" />,
  services: <Wrench className="size-4" />,
}

export function Hero() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const sample = useOpenSample()

  const types = useQuery({ queryKey: ['business-types'], queryFn: api.businessTypes, staleTime: Infinity })
  const places = useQuery({ queryKey: ['places'], queryFn: api.places, staleTime: Infinity })

  const [category, setCategory] = useState<Category>('food')
  const [type, setType] = useState('')
  // "Something else": the kind the owner types; the intake works out what it is.
  const [other, setOther] = useState('')
  const custom = type === 'custom'
  const [query, setQuery] = useState('')
  const [place, setPlace] = useState<PlaceHit | null>(null)
  const [hoverGo, setHoverGo] = useState(false)
  // Said instead of typed: the intake opens with everything Centrix heard filled in.
  const voiceInput = useVoiceInput((fill) => navigate('/start', { state: { voice: fill } }))

  const typeList = useMemo(() => byName(types.data?.types ?? [], lang), [types.data, lang])
  const shown = typeList.filter((item) => categoryOf(item.key) === category)
  const chosen = typeList.find((item) => item.key === type)
  const hits = useMemo(() => findPlaces(query, places.data?.regions ?? []), [query, places.data])

  const typeName = chosen ? tidy(pick(chosen.names, lang)) : custom ? other.trim() : ''
  const placeName = place ? shortName(place.names, lang) : ''

  // What Centrix says and how it looks, from the most recent thing that happened.
  const typePulse = usePulse(type, 1800)
  const placePulse = usePulse(place?.district ?? '', 1800)
  let mood: CentrixMood = 'idle'
  let line = t('start.say.hello')
  if (voiceInput.line && voiceInput.mood) {
    mood = voiceInput.mood
    line = voiceInput.line
  } else if (sample.isPending || sample.isSuccess) {
    mood = 'count'
    line = t('start.say.example')
  } else if (hoverGo) {
    mood = 'celebrate'
    line = t('start.say.go')
  } else if (query.trim() && !place) {
    mood = 'search'
    line = t('start.say.typing', { place: query.trim() })
  } else if (place) {
    mood = placePulse ? 'happy' : 'listen'
    line = t('start.say.place', { place: placeName })
  } else if (custom && other.trim()) {
    mood = 'listen'
    line = t('start.say.custom', { text: other.trim() })
  } else if (type && !custom) {
    mood = typePulse ? 'happy' : 'listen'
    line = t('start.say.type', { type: typeName })
  }

  const go = () => {
    const params = new URLSearchParams()
    if (custom && other.trim()) params.set('custom', other.trim())
    else if (custom) params.set('other', '1')
    else if (type) params.set('type', type)
    if (place) {
      params.set('r', place.region)
      params.set('d', place.district)
    }
    const search = params.toString()
    navigate(search ? `/start?${search}` : '/start')
  }

  return (
    <section className="relative mx-auto grid max-w-[76rem] gap-x-10 gap-y-6 px-4 pt-6 pb-16 sm:px-8 sm:pt-10 lg:grid-cols-[minmax(0,1fr)_19rem] lg:pt-14">
      <div className="min-w-0">
        <p className="inline-flex items-center gap-2 rounded-full border border-line bg-white/80 py-1 pr-3.5 pl-1.5 text-[0.85rem] font-medium text-ink shadow-card backdrop-blur">
          <span className="grid size-6 place-items-center rounded-full bg-violet-wash text-violet-ink">
            <Sparkles className="size-3.5" aria-hidden="true" />
          </span>
          {t('start.badge')}
        </p>
        <h1 className="mt-5 text-[clamp(2.3rem,5.4vw,4.3rem)] leading-[0.98] font-semibold tracking-[-0.045em] text-ink">
          {t('start.title.a')}
          <br />
          <span className="text-brand-strong">{t('start.title.b')}</span>
        </h1>
        <p className="mt-5 max-w-[58ch] text-[1.05rem] leading-relaxed text-quiet sm:text-[1.12rem]">{t('start.lead')}</p>

        {/* Centrix on narrow screens: beside its words, above the card. */}
        <div className="mt-6 flex items-end gap-2 lg:hidden">
          <Centrix mood={mood} size={84} look="up" className="-mb-2 shrink-0" />
          <Bubble line={line} className="mb-6" tail="left" />
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault()
            go()
          }}
          className="relative mt-5 rounded-[1.6rem] border border-line bg-white p-2 shadow-window lg:mt-9"
        >
          <div className="px-3 pt-3 pb-1 sm:px-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-[1.15rem] font-semibold text-ink sm:text-[1.25rem]">{t('start.prompt.q')}</h2>
              <FluidTabs
                label={t('start.prompt.types')}
                value={category}
                onChange={(id) => setCategory(id as Category)}
                className="w-full sm:w-auto"
                tabs={CATEGORIES.map((id) => ({ id, label: t(`start.cat.${id}`), icon: CATEGORY_ICON[id] }))}
              />
            </div>
            <ul className="mt-4 flex min-h-[2.5rem] flex-wrap content-start gap-2" aria-label={t('start.prompt.types')}>
              {shown.map((item) => {
                const active = item.key === type
                return (
                  <li key={item.key}>
                    <button
                      type="button"
                      aria-pressed={active}
                      onClick={() => setType(active ? '' : item.key)}
                      className={cn(
                        'inline-flex h-10 items-center gap-2 rounded-full border pr-4 pl-2 text-[0.92rem] font-medium transition-[background-color,border-color,transform] duration-200 active:scale-[0.97]',
                        active
                          ? 'border-brand bg-brand-wash text-ink'
                          : 'border-line bg-cloud text-ink hover:border-ink/25 hover:bg-white',
                      )}
                    >
                      <span
                        className={cn(
                          'grid size-7 place-items-center rounded-full transition-colors',
                          active ? 'bg-brand text-on-brand' : 'bg-white text-quiet',
                        )}
                      >
                        {active ? <Check className="size-4" aria-hidden="true" /> : <TypeIcon type={item.key} className="size-4" />}
                      </span>
                      {tidy(pick(item.names, lang))}
                    </button>
                  </li>
                )
              })}
              {types.isPending &&
                Array.from({ length: 5 }, (_, i) => <li key={i} className="h-10 w-32 animate-pulse rounded-full bg-cloud" />)}
              {!types.isPending && (
                <li>
                  <button
                    type="button"
                    aria-pressed={custom}
                    onClick={() => setType(custom ? '' : 'custom')}
                    className={cn(
                      'inline-flex h-10 items-center gap-2 rounded-full border pr-4 pl-2 text-[0.92rem] font-medium transition-[background-color,border-color,transform] duration-200 active:scale-[0.97]',
                      custom ? 'border-brand bg-brand-wash text-ink' : 'border-dashed border-ink/25 bg-white text-ink hover:border-ink/40',
                    )}
                  >
                    <span className={cn('grid size-7 place-items-center rounded-full transition-colors', custom ? 'bg-brand text-on-brand' : 'bg-cloud text-quiet')}>
                      {custom ? <Check className="size-4" aria-hidden="true" /> : <Plus className="size-4" aria-hidden="true" />}
                    </span>
                    {t('intake.custom.chip')}
                  </button>
                </li>
              )}
            </ul>
            {custom && (
              <div className="mt-3">
                <label htmlFor="start-other" className="sr-only">
                  {t('intake.custom.label')}
                </label>
                <input
                  id="start-other"
                  autoFocus
                  autoComplete="off"
                  maxLength={120}
                  value={other}
                  onChange={(event) => setOther(event.target.value)}
                  placeholder={`${t('intake.custom.label')} ${t('intake.custom.placeholder')}`}
                  className="h-12 w-full rounded-[0.95rem] border-2 border-line bg-white px-3.5 text-[1rem] text-ink outline-none transition-colors placeholder:text-quiet/80 focus:border-brand"
                />
              </div>
            )}
          </div>

          <div className="mt-2 flex flex-col gap-2 rounded-[1.2rem] bg-cloud p-2 sm:flex-row sm:items-center">
            <div className="flex h-12 min-h-12 min-w-0 flex-1 items-center rounded-[0.95rem] bg-white px-3.5 ring-1 ring-line focus-within:ring-2 focus-within:ring-brand">
              <span className="mr-2 hidden text-[0.8rem] font-semibold text-quiet sm:inline">{t('start.prompt.where')}</span>
              <CommandSearch
                className="h-full flex-1"
                label={t('start.prompt.where')}
                placeholder={t('start.prompt.place')}
                icon={<MapPin className="size-4.5" aria-hidden="true" />}
                query={query}
                onQuery={(next) => {
                  setQuery(next)
                  setPlace(null)
                }}
                empty={t('start.places.none')}
                items={hits.map((hit) => ({
                  id: `${hit.region}-${hit.district}`,
                  title: tidy(pick(hit.names, lang)),
                  section: hit.city ? t('start.places.city') : t('start.places.regions'),
                  icon: <MapPin className="size-4" aria-hidden="true" />,
                }))}
                onPick={(item) => {
                  const hit = hits.find((h) => `${h.region}-${h.district}` === item.id)
                  if (!hit) return
                  setPlace(hit)
                  setQuery(tidy(pick(hit.names, lang)))
                }}
              />
            </div>
            <div className="flex gap-2">
              {voiceInput.supported && <MicPill input={voiceInput} compact />}
              <button
                type="submit"
                onPointerEnter={() => setHoverGo(true)}
                onPointerLeave={() => setHoverGo(false)}
                onFocus={() => setHoverGo(true)}
                onBlur={() => setHoverGo(false)}
                className="group inline-flex h-12 min-w-0 flex-1 shrink-0 items-center justify-center gap-2 rounded-full bg-brand pr-2 pl-5 whitespace-nowrap sm:flex-none text-[1rem] font-semibold text-on-brand shadow-cta transition-[background-color,transform] hover:bg-brand-hover active:scale-[0.98]"
              >
                {t('start.go')}
                <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:translate-x-0.5">
                  <ArrowRight className="size-4" aria-hidden="true" />
                </span>
              </button>
            </div>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-1">
          <p className="text-[0.88rem] text-quiet">{t('start.free')}</p>
          <button
            type="button"
            onClick={() => sample.mutate()}
            disabled={sample.isPending || sample.isSuccess}
            className="group inline-flex items-center gap-2.5 rounded-full text-[0.92rem] font-semibold text-ink disabled:cursor-progress"
          >
            <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:scale-105">
              <Play className="size-3.5 fill-current" aria-hidden="true" />
            </span>
            <span>
              {sample.isPending || sample.isSuccess ? t('start.example.opening') : t('start.example')}
              <span className="font-normal text-quiet"> · {t('start.example.who')}</span>
            </span>
          </button>
        </div>
        {sample.isError && (
          <p role="alert" className="mt-3 text-[0.9rem] font-medium text-loss">
            {t('start.failed')}
          </p>
        )}
      </div>

      {/* Centrix beside the card on wide screens. */}
      <div className="relative hidden lg:block" aria-hidden="true">
        <div className="sticky top-24 flex flex-col items-center pt-40">
          <div className="pointer-events-none absolute top-44 size-72 rounded-full bg-[radial-gradient(circle,rgb(79_143_255/0.2),transparent_65%)]" />
          <Bubble line={line} tail="bottom" className="relative mb-3 -ml-10 w-[16.5rem]" />
          <Centrix mood={mood} size={248} look="follow" className="relative" />
        </div>
      </div>
    </section>
  )
}

function Bubble({ line, tail, className }: { line: string; tail: 'left' | 'bottom'; className?: string }) {
  return (
    <div className={cn('min-w-0', className)}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={line}
          initial={{ opacity: 0, y: 6, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.2 }}
        >
          <CentrixSays tail={tail} className="text-[0.95rem]">
            <span aria-live="polite">{line}</span>
          </CentrixSays>
        </motion.div>
      </AnimatePresence>
    </div>
  )
}
