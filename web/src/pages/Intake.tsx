// /start: the intake as a conversation. Centrix asks one thing at a time; the brief beside the
// chat fills in as the owner answers. "Start research" creates the business and opens its run.

import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { ArrowRight, Check, Info, MousePointerClick, Plus, Sparkles, X } from 'lucide-react'
import { AnimatePresence, MotionConfig } from 'motion/react'
import { useEffect, useEffectEvent, useMemo, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import type { CentrixMood } from '@/components/brand/centrix'
import { Logo } from '@/components/brand/logo'
import { HexMap } from '@/components/map'
import { byName, categoryOf, CATEGORIES, type Category } from '@/components/start/catalog'
import { Chip, NumberField } from '@/components/start/fields'
import { useDebounced, usePulse } from '@/components/start/hooks'
import { Brief, Progress, SpotCards, STEPS, Turn, VoiceExchange, type Step } from '@/components/start/intake-parts'
import { LanguageSwitch } from '@/components/start/language'
import { insideArea, launch, TASHKENT, toDraft, type Answers } from '@/components/start/sample'
import { TypeIcon } from '@/components/start/type-icon'
import { useVoiceInput } from '@/components/start/use-voice-input'
import { MicPill } from '@/components/start/voice-input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { api, pick, startApi, type BusinessType, type Classified, type CustomKind, type FigureName, type LatLon, type VoiceFill } from '@/lib/api'
import { compact, number, tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { speak } from '@/lib/voice'

const BLANK: Answers = { type: '', region: TASHKENT, district: 'all', check: 0, customers: 0, own: 0, loan: 0, extras: null }

/** A new kind of business brings its own typical figures. */
function withType(answers: Answers, chosen: BusinessType): Answers {
  // What it costs to start: the middle of the published range, else a round hundred million.
  const cost = chosen.startup_cost ? Math.round((chosen.startup_cost.low + chosen.startup_cost.high) / 2e6) : 100
  const loan = Math.round((cost * 0.57) / 5) * 5
  return {
    ...answers,
    type: chosen.key,
    extras: null,
    custom: null,
    findOut: [],
    check: chosen.avg_check,
    customers: chosen.customers_per_day,
    cost,
    loan,
    own: Math.max(0, cost - loan),
  }
}

/** Figures a kind the owner named starts with left to Centrix: there is no typical figure to prefill. */
const CUSTOM_FIND_OUT: FigureName[] = ['startup_cost', 'avg_check', 'customers_per_day']

/**
 * A kind the owner named: no typical figures are prefilled, so Centrix researches them unless the
 * owner chooses to enter their own ("Continue" never stops on an empty figure).
 */
function withCustom(answers: Answers, kind: CustomKind): Answers {
  return {
    ...answers,
    type: 'custom',
    custom: kind,
    findOut: [...CUSTOM_FIND_OUT],
    extras: null,
    check: 0,
    customers: 0,
    cost: undefined,
    own: 0,
    loan: 0,
  }
}

/** Figures the owner said by voice are theirs: Centrix no longer needs to find them out. */
function keepSpoken(answers: Answers, said: Partial<Answers>): Answers {
  if (!answers.findOut?.length) return answers
  const given: FigureName[] = []
  if (said.cost !== undefined) given.push('startup_cost')
  if (said.check !== undefined) given.push('avg_check')
  if (said.customers !== undefined) given.push('customers_per_day')
  return given.length ? { ...answers, findOut: answers.findOut.filter((item) => !given.includes(item)) } : answers
}

/** A figure the owner said they don't know, or now gives themselves. */
function leaveToCentrix(answers: Answers, figure: FigureName, unknown: boolean): Answers {
  const rest = (answers.findOut ?? []).filter((item) => item !== figure)
  const findOut = unknown ? [...rest, figure] : rest
  // Without a cost there is no gap to borrow for yet: the report shows the banks once it's found.
  return { ...answers, findOut, ...(figure === 'startup_cost' && unknown ? { cost: undefined, loan: 0 } : {}) }
}

/** "Centrix will find this out", in place of a number field, with a way back to typing it. */
function FindOut({ label, note, back, onBack }: { label: string; note: string; back: string; onBack: () => void }) {
  return (
    <div>
      <p className="block text-[0.95rem] font-semibold text-ink">{label}</p>
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-3 rounded-[1.1rem] border-2 border-violet/25 bg-violet-wash px-4 py-3">
        <span className="flex min-w-0 items-center gap-2.5 text-[0.95rem] font-medium text-ink">
          <Sparkles className="size-4.5 shrink-0 text-violet-ink" aria-hidden="true" />
          {note}
        </span>
        <button type="button" onClick={onBack} className="text-[0.88rem] font-medium text-violet-ink underline decoration-violet/30 underline-offset-4 hover:decoration-violet">
          {back}
        </button>
      </div>
    </div>
  )
}

/** The start-up money in millions: what it costs, what's missing from the owner's own, and whether that's enough. */
function moneyOf(answers: Answers) {
  const cost = answers.cost ?? answers.own + answers.loan
  return { cost, gap: Math.max(0, cost - answers.own), enough: cost > 0 && answers.own >= cost }
}

/** When the owner said their money or the cost but not the loan, a loan they take covers what's missing. */
function fitLoan(answers: Answers, said: Partial<Answers>): Answers {
  if (said.loan !== undefined || answers.loan === 0 || (said.own === undefined && said.cost === undefined)) return answers
  return { ...answers, loan: moneyOf(answers).gap }
}

/** The figures the owner said, in the form's units: money in millions, as said. */
function spoken(fill: VoiceFill): Partial<Answers> {
  const { own, loan, startup_cost, no_loan, check, customers, rent } = fill.fields
  const out: Partial<Answers> = {}
  if (own !== undefined) out.own = Math.round(own / 1e5) / 10
  if (startup_cost !== undefined) out.cost = Math.round(startup_cost / 1e5) / 10
  if (no_loan) out.loan = 0
  else if (loan !== undefined) out.loan = Math.round(loan / 1e5) / 10
  if (check !== undefined) out.check = check
  if (customers !== undefined) out.customers = customers
  if (rent !== undefined) out.rent = rent
  return out
}

function Choice({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: { value: string; label: string }[]
}) {
  return (
    <label className="block min-w-0">
      <span className="text-[0.8rem] font-semibold text-quiet">{label}</span>
      <Select value={value} onValueChange={(next) => next && onChange(next as string)} items={options}>
        <SelectTrigger
          aria-label={label}
          className="mt-1.5 h-12 w-full rounded-[0.9rem] border-2 border-line bg-white px-3.5 text-[0.95rem] font-medium text-ink hover:border-ink/25 data-[size=default]:h-12"
        >
          <SelectValue />
        </SelectTrigger>
        <SelectContent alignItemWithTrigger={false} align="start" className="max-h-80 min-w-64">
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value} className="py-2.5 text-[0.95rem]">
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  )
}

function Next({ children, disabled, onClick }: { children: ReactNode; disabled?: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className="group mt-5 inline-flex h-12 items-center gap-2 rounded-full bg-ink pr-4 pl-6 font-semibold text-white transition-[background-color,opacity,transform] hover:bg-ink-soft active:scale-[0.98] disabled:pointer-events-none disabled:opacity-35"
    >
      {children}
      <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
    </button>
  )
}

export default function Intake() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const location = useLocation()
  const bottom = useRef<HTMLDivElement>(null)

  const types = useQuery({ queryKey: ['business-types'], queryFn: api.businessTypes, staleTime: Infinity })
  const places = useQuery({ queryKey: ['places'], queryFn: api.places, staleTime: Infinity })
  const mapMeta = useQuery({ queryKey: ['map-meta'], queryFn: startApi.mapMeta, staleTime: Infinity })

  const [step, setStep] = useState(0)
  const [answers, setAnswers] = useState<Answers>(BLANK)
  const [category, setCategory] = useState<Category>('food')
  const [pin, setPin] = useState<LatLon | null>(null)
  const [mapFailed, setMapFailed] = useState(false)
  // The suggested spot under the mouse or focus: its pin is lifted on the map.
  const [hovered, setHovered] = useState<number | null>(null)
  // The spot Centrix took itself when the owner went on with neither a pin nor a district.
  const [autoSpot, setAutoSpot] = useState<LatLon | null>(null)
  // Once the map has drawn, a later hiccup (a tile, a layer) is not a reason to drop it.
  const mapReady = useRef(false)
  const [invalid, setInvalid] = useState(false)

  // "Something else": what the owner typed, and Centrix's reading of it.
  const [otherOpen, setOtherOpen] = useState(() => !!params.get('other') || !!params.get('custom'))
  const [otherText, setOtherText] = useState('')
  const [classified, setClassified] = useState<Classified | null>(null)

  const typeList = useMemo(() => byName(types.data?.types ?? [], lang), [types.data, lang])
  const regionList = useMemo(() => places.data?.regions ?? [], [places.data])
  // Figures the owner said by voice: a kind of business picked later keeps them.
  const voiced = useRef<Partial<Answers>>({})
  const update = (patch: Partial<Answers>) => {
    for (const name of Object.keys(patch)) delete voiced.current[name as keyof Answers]
    setAnswers((current) => ({ ...current, ...patch }))
  }
  const typed = (current: Answers, chosen: BusinessType) => fitLoan({ ...withType(current, chosen), ...voiced.current }, voiced.current)

  const classify = useMutation({
    mutationFn: (text: string) => api.classifyBusiness(text, lang),
    onSuccess: (result) => {
      setClassified(result)
      const same = result.same ? typeList.find((item) => item.key === result.same) : undefined
      if (same) {
        setOtherOpen(false)
        setCategory(categoryOf(same.key))
        setAnswers((current) => typed(current, same))
      } else if (result.ok && result.profile) {
        const kind = result.profile
        setAnswers((current) => keepSpoken(fitLoan({ ...withCustom(current, kind), ...voiced.current }, voiced.current), voiced.current))
      }
      speak(result.say[lang], lang, result.ok ? 'happy' : 'think')
    },
  })
  const tellOther = (text: string) => {
    const clean = text.trim()
    if (!clean || classify.isPending) return
    setOtherOpen(true)
    setOtherText(clean)
    classify.mutate(clean)
  }

  // ---------------------------------------------------------------- told by voice
  // The latest recording: the owner's words and Centrix's confirmation, shown in the chat.
  const [fill, setFill] = useState<VoiceFill | null>(null)
  const filled = usePulse(fill, 2600)
  const stepRef = useRef(0)
  const applyFill = (heard: VoiceFill) => {
    const v = heard.fields
    const chosen = typeList.find((item) => item.key === v.type)
    const where = regionList.find((r) => r.code === v.region)
    voiced.current = { ...voiced.current, ...spoken(heard) }
    setAnswers((current) => {
      let next = chosen && chosen.key !== current.type ? withType(current, chosen) : current
      if (where) next = { ...next, region: where.code, district: where.districts.some((d) => d.code === v.district) ? v.district! : 'all' }
      return keepSpoken(fitLoan({ ...next, ...voiced.current }, voiced.current), voiced.current)
    })
    if (chosen) setCategory(categoryOf(chosen.key))
    if (where) setPin(null)
    setFill(heard)
    if (!chosen && v.custom_text) tellOther(v.custom_text)
    else speak(heard.say, lang, 'happy')
    // Steps already answered stay answered; the rest count when everything in them was said.
    const said: Record<Exclude<Step, 'go'>, boolean> = {
      type: !!chosen || !!answers.type,
      // "Tashkent" alone is not yet a place: the place step offers spots across the city.
      place: !!where && (where.code !== TASHKENT || where.districts.some((d) => d.code === v.district)),
      money: v.own !== undefined && v.loan !== undefined,
      sales: v.check !== undefined && v.customers !== undefined,
    }
    const open = (['type', 'place', 'money', 'sales'] as const).findIndex((s, index) => !(said[s] || index < stepRef.current))
    go(open < 0 ? 4 : open)
  }

  // What the landing page carried over: a kind of business and a place.
  // Or everything the owner said there by voice (router state).
  const [carried] = useState(() => (location.state as { voice?: VoiceFill } | null)?.voice ?? null)
  const fillCarried = useEffectEvent((heard: VoiceFill) => applyFill(heard))
  const tellCarried = useEffectEvent((text: string) => tellOther(text))
  const prefilled = useRef(false)
  useEffect(() => {
    if (prefilled.current || !typeList.length || !regionList.length) return
    prefilled.current = true
    if (carried) {
      fillCarried(carried)
      return
    }
    const type = typeList.find((item) => item.key === params.get('type'))
    const region = regionList.find((r) => r.code === params.get('r'))
    const district = region?.districts.find((d) => d.code === params.get('d'))
    const other = params.get('custom')?.trim()
    if (other) tellCarried(other)
    setAnswers((current) => {
      let next = type ? typed(current, type) : current
      if (region) next = { ...next, region: region.code, district: district?.code ?? 'all' }
      return next
    })
    if (type) {
      setCategory(categoryOf(type.key))
      stepRef.current = 1
      setStep(1)
    }
  }, [typeList, regionList, params, carried])

  const chosenType = typeList.find((item) => item.key === answers.type)
  const custom = answers.custom ?? null
  const typeName = custom ? tidy(pick(custom.names, lang)) : chosenType ? tidy(pick(chosenType.names, lang)) : ''
  // What the map is asked about: one of our types, or the named kind with its categories.
  const typeRef = custom ?? answers.type
  const typeKey = custom ? `custom:${custom.competitors.join(',')}` : answers.type
  const leftOut = custom ? (answers.findOut ?? []) : []
  const unknown = (figure: FigureName) => leftOut.includes(figure)
  const toggleUnknown = (figure: FigureName, value: boolean) => setAnswers((current) => leaveToCentrix(current, figure, value))
  const region = regionList.find((r) => r.code === answers.region)
  const district = region?.districts.find((d) => d.code === answers.district)
  const inTashkent = answers.region === TASHKENT
  const showMap = inTashkent && !!mapMeta.data?.available && !mapFailed
  const districtPoint = mapMeta.data?.districts.find((d) => d.code === answers.district) ?? null
  const pinOutside = !!pin && !!mapMeta.data && !insideArea(pin, mapMeta.data.area)
  // The point the plan starts from: the pin, else the district's own middle (Tashkent only).
  const point: LatLon | null = inTashkent ? (pin && !pinOutside ? pin : districtPoint) : null
  const placeRaw = tidy(pick((district ?? region)?.names, lang))
  const placeName = placeRaw.charAt(0).toUpperCase() + placeRaw.slice(1)

  const draft = useMemo(
    () => (answers.type ? toDraft(answers, lang, regionList, typeList) : null),
    [answers, lang, regionList, typeList],
  )
  const settled = useDebounced(draft, 220)
  const preview = useQuery({
    queryKey: ['preview', settled],
    queryFn: ({ signal }) => api.preview(settled!, signal),
    placeholderData: keepPreviousData,
    enabled: !!settled && (answers.check > 0 || unknown('avg_check')) && (answers.customers > 0 || unknown('customers_per_day')),
  })
  const expected = preview.data?.results.model.scenarios.find((s) => s.name === 'expected') ?? null
  // A named kind has no typical ranges to show: only our own types do.
  const benchmark = custom ? undefined : preview.data?.results.benchmark

  const around = useQuery({
    queryKey: ['around-detail', typeKey, pin, lang],
    queryFn: ({ signal }) => startApi.aroundDetail(typeRef, pin!, lang, 500, signal),
    enabled: !!pin && !!answers.type && !pinOutside && showMap,
    staleTime: Infinity,
  })

  // Without a pin in a Tashkent district, Centrix suggests three spots there; with no district at
  // all, the three best across the city, one per district (nothing is saved).
  const cityWide = inTashkent && answers.district === 'all'
  const suggestions = useQuery({
    queryKey: ['suggest', typeKey, cityWide ? 'all' : answers.district, lang],
    queryFn: ({ signal }) => startApi.suggest(typeRef, cityWide ? 'all' : answers.district, lang, signal),
    enabled: STEPS[step] === 'place' && showMap && (!!districtPoint || cityWide) && !pin && !!answers.type,
    staleTime: Infinity,
    retry: false,
  })
  const spots = !pin && showMap && (districtPoint || cityWide) && suggestions.data?.available ? suggestions.data.spots : []
  const cityScope = cityWide && suggestions.data?.scope === 'city'
  /** A city-wide spot also sets its district, so the statistics and the brief name the right place. */
  const takeSpot = (index: number) => {
    const spot = spots[index]
    if (!spot) return null
    setHovered(null)
    setPin({ lat: spot.lat, lon: spot.lon })
    if (spot.district) update({ district: spot.district.code })
    return spot
  }
  const pickSpot = (index: number) => {
    if (takeSpot(index)) setAutoSpot(null)
  }
  // Going on with neither a pin nor a district: Centrix starts from city-wide spot 1 and says so.
  const finishPlace = () => {
    const first = cityScope && !pin ? takeSpot(0) : null
    if (first?.district) setAutoSpot({ lat: first.lat, lon: first.lon })
    go(2)
  }
  const autoUsed = !!autoSpot && !!pin && pin.lat === autoSpot.lat && pin.lon === autoSpot.lon

  const create = useMutation({
    mutationFn: () => launch(toDraft(answers, lang, regionList, typeList), point, lang),
    onSuccess: (id) => navigate(`/b/${id}/run`),
  })

  // Each new question scrolls into view.
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    const timer = setTimeout(() => bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }), 120)
    return () => clearTimeout(timer)
  }, [step])

  function go(next: number) {
    setInvalid(false)
    const step = Math.max(0, Math.min(STEPS.length - 1, next))
    stepRef.current = step
    setStep(step)
  }
  const pickTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(() => () => clearTimeout(pickTimer.current ?? undefined), [])
  const pickType = (item: BusinessType) => {
    setAnswers((current) => typed(current, item))
    clearTimeout(pickTimer.current ?? undefined)
    pickTimer.current = setTimeout(() => go(1), 550)
  }
  const finishSales = () => {
    if ((answers.check <= 0 && !unknown('avg_check')) || (answers.customers <= 0 && !unknown('customers_per_day'))) return setInvalid(true)
    go(4)
  }

  const voiceInput = useVoiceInput(applyFill)

  // ---------------------------------------------------------------- what Centrix says
  const questions: Record<Step, string> = {
    type: t('intake.q.type'),
    // Once Centrix has taken city-wide spot 1 itself, the place turn says so.
    place: autoUsed ? t('intake.say.autoSpot', { place: placeName }) : t('intake.q.place'),
    money: t(custom ? 'intake.q.moneyCustom' : 'intake.q.money'),
    sales: t(custom ? 'intake.q.salesCustom' : 'intake.q.sales'),
    go: t('intake.q.go'),
  }

  const money = moneyOf(answers)
  const total = money.cost
  const profit = expected?.profit_after_loan ?? 0
  const key: Step = STEPS[step]
  let line = ''
  let mood: CentrixMood = 'listen'
  if (create.isPending || create.isSuccess) {
    line = t('start.say.go')
    mood = 'celebrate'
  } else if (voiceInput.line && voiceInput.mood) {
    line = voiceInput.line
    mood = voiceInput.mood
  } else if (filled) {
    mood = 'happy'
    line = key === 'go' ? t('intake.q.go') : questions[key]
  } else if (key === 'type') {
    line = t('intake.q.type')
    mood = answers.type ? 'happy' : 'idle'
    if (classify.isPending) {
      line = t('intake.custom.thinking')
      mood = 'think'
    } else if (classify.isError && otherOpen) {
      line = t('intake.custom.failed')
      mood = 'think'
    } else if (classified && otherOpen && (custom || !classified.ok)) {
      line = classified.say[lang]
      mood = classified.ok ? 'happy' : 'think'
    }
  } else if (key === 'place') {
    line = t('intake.q.place')
    if (pinOutside) {
      line = t('intake.say.outside')
      mood = 'think'
    } else if (pin && around.isFetching) {
      line = t('intake.say.counting')
      mood = 'search'
    } else if (pin && around.data?.competitors_countable === false) {
      line = t('intake.say.noCategories')
      mood = 'listen'
    } else if (pin && around.data?.competitors) {
      line = around.data.competitors.count > 0 ? t('intake.say.found', { headline: around.data.competitors.headline }) : t('intake.say.none')
      mood = 'happy'
    } else if (!pin && spots.length) {
      // "Near a metro or bazaar" only when every spot met that condition.
      const nearHub = spots.length === 3 && !!suggestions.data?.hub_within_m
      line = cityScope ? t('intake.say.suggestCity') : t(nearHub ? 'intake.say.suggest' : 'intake.say.suggestSome', { place: placeName })
      mood = 'happy'
    } else if (!pin && suggestions.isFetching) mood = 'search'
    else if (!showMap && !inTashkent) line = t('intake.place.noMap')
  } else if (key === 'money') {
    line = t(custom ? 'intake.q.moneyCustom' : 'intake.q.money')
    mood = preview.isFetching ? 'count' : 'listen'
  } else if (key === 'sales') {
    line = t(custom ? 'intake.q.salesCustom' : 'intake.q.sales')
    mood = preview.isFetching ? 'count' : profit < 0 && !leftOut.length ? 'think' : 'listen'
  } else {
    line = t('intake.q.go')
    mood = 'happy'
  }

  // ---------------------------------------------------------------- answers as the owner's words
  const answerText: Record<Exclude<Step, 'go'>, string> = {
    type: typeName,
    place: autoUsed ? t('intake.a.autoSpot', { place: placeName }) : pin && !pinOutside ? t('intake.a.pin', { place: placeName }) : placeName,
    money: [
      unknown('startup_cost') ? t('intake.a.findCost') : answers.cost !== undefined ? t('intake.a.cost', { cost: number(money.cost) }) : '',
      answers.loan > 0 ? t('intake.a.money', { own: number(answers.own), loan: number(answers.loan) }) : t('intake.a.moneyNoLoan', { own: number(answers.own) }),
      answers.rent ? t('intake.a.rent', { rent: number(Math.round(answers.rent / 1e5) / 10) }) : '',
    ]
      .filter(Boolean)
      .join(' · '),
    sales: leftOut.some((f) => f !== 'startup_cost')
      ? [
          unknown('avg_check') ? t('intake.a.findCheck') : t('intake.a.check', { check: number(answers.check) }),
          unknown('customers_per_day') ? t('intake.a.findCustomers') : t('intake.a.customers', { customers: number(answers.customers) }),
        ].join(' · ')
      : t('intake.a.sales', { check: number(answers.check), customers: number(answers.customers) }),
  }
  const reaction: Partial<Record<Step, string>> = {
    // Figures from the form, never from the AI.
    money: unknown('startup_cost')
      ? t('intake.say.costLater')
      : money.enough
      ? t('intake.say.enough')
      : money.gap > 0
        ? t(answers.loan > 0 ? 'intake.say.gapLoan' : 'intake.say.gap', {
            cost: number(money.cost),
            own: number(answers.own),
            gap: number(money.gap),
            loan: number(answers.loan),
          })
        : answers.loan > 0
          ? t('intake.say.money', { total: number(total), own: number(answers.own), loan: number(answers.loan) })
          : t('intake.say.moneyNoLoan', { total: number(total) }),
    // With figures left to Centrix, no profit is said until the research has found them.
    sales: leftOut.length
      ? t('intake.say.findOut')
      : expected
      ? profit < 0
        ? t('intake.say.loss', { loss: compact(Math.abs(profit), lang) })
        : answers.loan > 0
          ? t('intake.say.profit', { profit: compact(profit, lang) })
          : t('intake.say.profitNoLoan', { profit: compact(profit, lang) })
      : undefined,
  }

  // ---------------------------------------------------------------- the inputs
  const steps = { less: t('intake.less'), more: t('intake.more') }
  const mln = t('intake.money.unit')
  /** A new cost or own sum: a loan that covered what was missing keeps covering it; enough money needs none. */
  const setMoney = (patch: { cost?: number; own?: number }) => {
    const after = moneyOf({ ...answers, cost: money.cost, ...patch })
    const loan = after.gap === 0 ? 0 : answers.loan > 0 && answers.loan === money.gap ? after.gap : answers.loan
    update({ cost: money.cost, ...patch, ...(loan !== answers.loan ? { loan } : {}) })
  }
  const regionOptions = regionList.map((r) => ({ value: r.code, label: pick(r.names, lang) }))
  const districtOptions = [
    { value: 'all', label: t('intake.place.all') },
    ...(region?.districts ?? []).map((d) => ({ value: d.code, label: pick(d.names, lang) })),
  ]

  const inputs: Record<Step, ReactNode> = {
    type: (
      <div>
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label={t('start.prompt.types')}>
          {CATEGORIES.map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={category === id}
              onClick={() => setCategory(id)}
              className={cn(
                'rounded-full px-3.5 py-1.5 text-[0.85rem] font-semibold transition-colors',
                category === id ? 'bg-ink text-white' : 'bg-white text-quiet ring-1 ring-line hover:text-ink',
              )}
            >
              {t(`start.cat.${id}`)}
            </button>
          ))}
        </div>
        <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {typeList
            .filter((item) => categoryOf(item.key) === category)
            .map((item) => {
              const active = item.key === answers.type
              return (
                <li key={item.key}>
                  <button
                    type="button"
                    aria-pressed={active}
                    onClick={() => pickType(item)}
                    className={cn(
                      'flex h-full min-h-[4.5rem] w-full items-center gap-3 rounded-[1rem] border-2 p-3 text-left transition-[border-color,background-color,transform] duration-200 hover:-translate-y-0.5',
                      active ? 'border-brand bg-brand-wash' : 'border-line bg-white hover:border-ink/25',
                    )}
                  >
                    <span className={cn('grid size-10 shrink-0 place-items-center rounded-xl', active ? 'bg-brand text-on-brand' : 'bg-cloud text-ink')}>
                      {active ? <Check className="size-5" aria-hidden="true" /> : <TypeIcon type={item.key} className="size-5" />}
                    </span>
                    <span className="text-[0.92rem] leading-snug font-semibold text-ink">{tidy(pick(item.names, lang))}</span>
                  </button>
                </li>
              )
            })}
          {types.isPending && Array.from({ length: 4 }, (_, i) => <li key={i} className="h-[4.5rem] animate-pulse rounded-[1rem] bg-white" />)}
          {!types.isPending && (
            <li>
              <button
                type="button"
                aria-pressed={!!custom}
                aria-expanded={otherOpen}
                aria-controls="intake-other"
                onClick={() => setOtherOpen((open) => !open || !!custom)}
                className={cn(
                  'flex h-full min-h-[4.5rem] w-full items-center gap-3 rounded-[1rem] border-2 p-3 text-left transition-[border-color,background-color,transform] duration-200 hover:-translate-y-0.5',
                  custom ? 'border-brand bg-brand-wash' : otherOpen ? 'border-ink/40 bg-white' : 'border-dashed border-ink/20 bg-white hover:border-ink/35',
                )}
              >
                <span className={cn('grid size-10 shrink-0 place-items-center rounded-xl', custom ? 'bg-brand text-on-brand' : 'bg-cloud text-ink')}>
                  {custom ? <Check className="size-5" aria-hidden="true" /> : <Plus className="size-5" aria-hidden="true" />}
                </span>
                <span className="min-w-0 text-[0.92rem] leading-snug font-semibold text-ink">
                  {custom ? typeName : t('intake.custom.chip')}
                  {custom && <span className="block text-[0.78rem] font-medium text-quiet">{t('intake.custom.chip')}</span>}
                </span>
              </button>
            </li>
          )}
        </ul>
        {otherOpen && (
          <form
            id="intake-other"
            onSubmit={(event) => {
              event.preventDefault()
              tellOther(otherText)
            }}
            className="mt-3 rounded-[1.25rem] border border-line bg-white p-3 shadow-card sm:p-4"
          >
            <label htmlFor="intake-other-text" className="block text-[0.95rem] font-semibold text-ink">
              {t('intake.custom.label')}
            </label>
            <div className="mt-2.5 flex flex-col gap-2 sm:flex-row">
              <input
                id="intake-other-text"
                autoFocus={!custom}
                autoComplete="off"
                maxLength={120}
                value={otherText}
                onChange={(event) => setOtherText(event.target.value)}
                placeholder={t('intake.custom.placeholder')}
                className="h-12 min-w-0 flex-1 rounded-[0.9rem] border-2 border-line bg-white px-3.5 text-[1rem] text-ink outline-none transition-colors placeholder:text-quiet/80 focus:border-brand"
              />
              <button
                type="submit"
                disabled={!otherText.trim() || classify.isPending}
                className="inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-full bg-ink px-5 font-semibold text-white transition-[background-color,opacity] hover:bg-ink-soft disabled:opacity-35"
              >
                {classify.isPending ? (
                  <Sparkles className="size-4 animate-pulse text-violet" aria-hidden="true" />
                ) : (
                  <ArrowRight className="size-4" aria-hidden="true" />
                )}
                {classify.isPending ? t('intake.custom.reading') : t('intake.custom.submit')}
              </button>
            </div>
            {custom && custom.notes.length > 0 && (
              <div className="mt-3 rounded-[0.9rem] bg-cloud p-3">
                <p className="text-[0.8rem] font-semibold text-quiet">{t('intake.custom.goodToKnow')}</p>
                <ul className="mt-1.5 space-y-1 text-[0.9rem] leading-relaxed text-ink">
                  {custom.notes.map((note) => (
                    <li key={note.en} className="flex gap-2">
                      <Info className="mt-0.5 size-4 shrink-0 text-violet-ink" aria-hidden="true" />
                      {note[lang]}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </form>
        )}
        {custom && <Next onClick={() => go(1)}>{t('intake.next')}</Next>}
      </div>
    ),
    place: (
      <div className="rounded-[1.25rem] border border-line bg-white p-3 shadow-card sm:p-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Choice
            label={t('intake.place.region')}
            value={answers.region}
            options={regionOptions}
            onChange={(code) => {
              update({ region: code, district: 'all' })
              setPin(null)
            }}
          />
          <Choice
            label={t('intake.place.district')}
            value={answers.district}
            options={districtOptions}
            onChange={(code) => {
              update({ district: code })
              setPin(null)
            }}
          />
        </div>
        {showMap ? (
          <div className="mt-3">
            <div className="relative overflow-hidden rounded-[0.9rem] ring-1 ring-line" role="group" aria-label={t('intake.place.mapLabel')}>
              <HexMap
                key={lang}
                lang={lang}
                point={pin && !pinOutside ? pin : null}
                start={districtPoint ?? mapMeta.data?.city ?? null}
                site={around.data ?? null}
                suggestions={spots}
                onSuggestion={pickSpot}
                activeSuggestion={hovered}
                onMove={setPin}
                onReady={() => (mapReady.current = true)}
                onFail={() => !mapReady.current && setMapFailed(true)}
                className="h-[17rem] sm:h-[21rem]"
              />
              {!pin && (
                <p className="pointer-events-none absolute top-3 left-3 flex max-w-[calc(100%-4.5rem)] items-center gap-2 rounded-full bg-white/95 py-2 pr-4 pl-3 text-[0.85rem] font-medium text-ink shadow-card">
                  <MousePointerClick className="size-4 shrink-0 text-violet-ink" aria-hidden="true" />
                  {t('intake.place.mapHint')}
                </p>
              )}
            </div>
            {spots.length > 0 && (
              <SpotCards spots={spots} rule={suggestions.data?.rule} onPick={pickSpot} onHover={setHovered} className="mt-3" />
            )}
            <p className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[0.85rem] text-quiet">
              {pin ? (
                <button type="button" onClick={() => setPin(null)} className="font-medium text-violet-ink underline decoration-violet/30 underline-offset-4 hover:decoration-violet">
                  {t('intake.place.clear')}
                </button>
              ) : (
                <span>
                  {districtPoint ? t('intake.place.skip') : cityScope && spots.length ? t('intake.place.skipSpot') : t('intake.place.skipCity')}
                </span>
              )}
            </p>
          </div>
        ) : (
          !inTashkent && (
            <p className="mt-3 flex gap-3 rounded-[0.9rem] bg-violet-wash p-3.5 text-[0.92rem] leading-relaxed text-ink">
              <Info className="mt-0.5 size-5 shrink-0 text-violet-ink" aria-hidden="true" />
              {t('intake.place.noMap')}
            </p>
          )
        )}
        <Next onClick={finishPlace}>{t('intake.next')}</Next>
      </div>
    ),
    money: (
      <div className="rounded-[1.25rem] border border-line bg-white p-4 shadow-card sm:p-5">
        <div className="space-y-6">
          {unknown('startup_cost') ? (
            <FindOut
              label={t('intake.money.cost')}
              note={t('intake.custom.findOut')}
              back={t('intake.custom.enter')}
              onBack={() => toggleUnknown('startup_cost', false)}
            />
          ) : (
          <NumberField
            label={t('intake.money.cost')}
            unit={mln}
            value={money.cost}
            step={money.cost < 50 ? 5 : 10}
            max={100_000}
            stepLabels={steps}
            onChange={(cost) => setMoney({ cost })}
            hint={
              chosenType?.startup_cost
                ? t('intake.money.typical', {
                    low: number(chosenType.startup_cost.low / 1e6),
                    high: number(chosenType.startup_cost.high / 1e6),
                    source: chosenType.startup_cost.source,
                  })
                : undefined
            }
          >
            {custom && <Chip onClick={() => toggleUnknown('startup_cost', true)}>{t('intake.custom.dontKnow')}</Chip>}
          </NumberField>
          )}
          <NumberField
            label={t('intake.money.own')}
            unit={mln}
            value={answers.own}
            step={answers.own < 50 ? 5 : 10}
            max={100_000}
            stepLabels={steps}
            onChange={(own) => setMoney({ own })}
          />
          {unknown('startup_cost') ? null : money.enough ? (
            <p className="flex gap-2.5 rounded-[0.9rem] bg-profit-wash p-3.5 text-[0.95rem] font-medium text-ink">
              <Check className="mt-0.5 size-5 shrink-0 text-profit" aria-hidden="true" />
              {t('intake.money.enough')}
            </p>
          ) : (
            <div>
              <p id="intake-borrow" className="text-[0.95rem] font-semibold text-ink">
                {t('intake.money.borrow')}
              </p>
              <div className="mt-2.5 flex flex-wrap gap-2" role="group" aria-labelledby="intake-borrow">
                <Chip active={answers.loan > 0} onClick={() => update({ loan: money.gap })}>
                  {t('intake.money.yes')}
                </Chip>
                <Chip active={answers.loan === 0} onClick={() => update({ loan: 0 })}>
                  {t('intake.money.noLoan')}
                </Chip>
              </div>
              {answers.loan > 0 && (
                <div className="mt-5">
                  <NumberField
                    label={t('intake.money.loan')}
                    unit={mln}
                    value={answers.loan}
                    step={answers.loan < 50 ? 5 : 10}
                    max={100_000}
                    stepLabels={steps}
                    onChange={(loan) => update({ loan })}
                  />
                </div>
              )}
            </div>
          )}
        </div>
        <Next onClick={() => go(3)}>{t('intake.next')}</Next>
      </div>
    ),
    sales: (
      <div className="rounded-[1.25rem] border border-line bg-white p-4 shadow-card sm:p-5">
        <div className="space-y-6">
          {unknown('avg_check') ? (
            <FindOut
              label={t('intake.sales.check')}
              note={t('intake.custom.findOut')}
              back={t('intake.custom.enter')}
              onBack={() => toggleUnknown('avg_check', false)}
            />
          ) : (
          <NumberField
            label={t('intake.sales.check')}
            unit={t('intake.sales.checkUnit')}
            value={answers.check}
            step={answers.check < 20_000 ? 1_000 : 5_000}
            max={50_000_000}
            stepLabels={steps}
            onChange={(check) => update({ check })}
            hint={benchmark ? t('intake.sales.range', { low: number(benchmark.avg_check[0]), high: number(benchmark.avg_check[2]) }) : undefined}
          >
            {custom && <Chip onClick={() => toggleUnknown('avg_check', true)}>{t('intake.custom.dontKnow')}</Chip>}
          </NumberField>
          )}
          {unknown('customers_per_day') ? (
            <FindOut
              label={t('intake.sales.customers')}
              note={t('intake.custom.findOut')}
              back={t('intake.custom.enter')}
              onBack={() => toggleUnknown('customers_per_day', false)}
            />
          ) : (
          <NumberField
            label={t('intake.sales.customers')}
            unit={t('intake.sales.customersUnit')}
            value={answers.customers}
            step={5}
            max={20_000}
            stepLabels={steps}
            onChange={(customers) => update({ customers })}
            hint={
              benchmark
                ? t('intake.sales.range', { low: number(benchmark.customers_per_day[0]), high: number(benchmark.customers_per_day[2]) })
                : undefined
            }
          >
            {benchmark && (
              <Chip onClick={() => update({ check: benchmark.avg_check[1], customers: benchmark.customers_per_day[1] })}>
                {t('intake.sales.useTypical')}
              </Chip>
            )}
            {custom && <Chip onClick={() => toggleUnknown('customers_per_day', true)}>{t('intake.custom.dontKnow')}</Chip>}
          </NumberField>
          )}
          {invalid && (
            <p role="alert" className="text-[0.92rem] font-medium text-loss">
              {t('intake.invalid')}
            </p>
          )}
        </div>
        <Next onClick={finishSales}>{t('intake.next')}</Next>
      </div>
    ),
    go: null,
  }

  const startButton = (wide: boolean) => (
    <div>
      <button
        type="button"
        onClick={() => create.mutate()}
        disabled={step < 4 || create.isPending || create.isSuccess}
        className={cn(
          'group inline-flex h-14 items-center justify-between gap-3 rounded-full bg-brand pr-2 pl-6 text-[1.05rem] font-semibold text-on-brand shadow-cta transition-[background-color,transform,opacity] hover:bg-brand-hover active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none',
          wide && 'w-full',
          (create.isPending || create.isSuccess) && 'disabled:cursor-progress disabled:opacity-100',
        )}
      >
        {create.isPending || create.isSuccess ? t('intake.going') : t('intake.go')}
        <span className="grid size-10 place-items-center rounded-full bg-ink text-white transition-transform group-hover:translate-x-0.5">
          <ArrowRight className="size-5" aria-hidden="true" />
        </span>
      </button>
      {create.isError && (
        <p role="alert" className="mt-3 text-[0.9rem] font-medium text-loss">
          {t('start.failed')}
        </p>
      )}
    </div>
  )

  const brief = (
    <Brief
      step={step}
      values={{
        type: answers.type ? typeName : undefined,
        place: step > 1 || pin || answers.district !== 'all' ? answerText.place : undefined,
        money:
          step > 2
            ? unknown('startup_cost')
              ? t('intake.brief.findOut')
              : answers.loan === 0 && money.gap > 0
              ? t('intake.brief.moneyGap', { total: number(total), gap: number(money.gap) })
              : t('intake.brief.money', { total: number(total) })
            : undefined,
        sales:
          step > 3
            ? leftOut.some((f) => f !== 'startup_cost')
              ? answerText.sales
              : t('intake.brief.sales', { check: number(answers.check), customers: number(answers.customers) })
            : undefined,
      }}
      figures={expected && !leftOut.length ? { profit, tax: expected.annual_taxes, payment: expected.loan_payment, hasLoan: answers.loan > 0 } : null}
      waiting={preview.isFetching}
      pending={custom && (leftOut.length || answers.check <= 0 || answers.customers <= 0) ? t('intake.brief.afterResearch') : undefined}
      action={step === 4 ? startButton(true) : undefined}
    />
  )

  return (
    <MotionConfig reducedMotion="user">
      <div className="dotgrid flex min-h-dvh flex-col bg-frost">
        <a href="#intake" className="skip-link">
          {t('common.skip')}
        </a>
        <header className="sticky top-0 z-40 bg-frost/75 backdrop-blur-md">
          <div className="mx-auto flex w-full max-w-[72rem] items-center justify-between gap-3 px-4 py-3 sm:px-8">
            <Link to="/" aria-label="Centrix" className="rounded-full">
              <Logo className="[&>span:last-child]:hidden sm:[&>span:last-child]:inline" />
            </Link>
            <Progress step={step} />
            <div className="flex items-center gap-2">
              <LanguageSwitch size="sm" />
              <Link
                to="/"
                aria-label={t('intake.close')}
                className="grid size-9 place-items-center rounded-full bg-white text-ink shadow-card transition-colors hover:bg-ink hover:text-white"
              >
                <X className="size-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </header>

        <main
          id="intake"
          aria-label={t('intake.label')}
          className="mx-auto grid w-full max-w-[72rem] flex-1 content-start gap-8 px-4 pt-4 pb-28 sm:px-8 lg:pb-16 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-10 lg:pt-8"
        >
          <ol className="min-w-0 space-y-6">
            <AnimatePresence initial={false}>
              {STEPS.slice(0, step + 1).map((s, index) => {
                const current = index === step
                return [
                  // What the owner said by voice, just above the question it leads to.
                  current && fill && <VoiceExchange key={`voice-${fill.transcript}`} transcript={fill.transcript} say={fill.say} />,
                  <Turn
                    key={s}
                    question={current ? (s === 'go' ? questions.go : line || questions[s]) : questions[s]}
                    hint={s === 'type' && !otherOpen && !custom ? t('intake.q.typeHint') : undefined}
                    mood={mood}
                    current={current}
                    answer={s !== 'go' ? answerText[s] : undefined}
                    onEdit={() => go(index)}
                  >
                    {inputs[s]}
                    {current && s !== 'go' && reaction[s] && index >= 2 && (
                      <p className="mt-3 text-[0.9rem] text-quiet" aria-live="polite">
                        {reaction[s]}
                      </p>
                    )}
                  </Turn>,
                ]
              })}
            </AnimatePresence>
            {step === 4 && <div className="sm:pl-[4.75rem] lg:hidden">{startButton(true)}</div>}
            <div ref={bottom} />
          </ol>

          <aside className="lg:sticky lg:top-20 lg:self-start">
            {brief}
            {voiceInput.supported && !create.isPending && !create.isSuccess && (
              <div className="mt-4 hidden justify-center lg:flex">
                <MicPill input={voiceInput} className="shadow-card" />
              </div>
            )}
          </aside>
        </main>
        {voiceInput.supported && !create.isPending && !create.isSuccess && (
          <div className="pointer-events-none fixed inset-x-0 bottom-0 z-30 flex justify-center lg:hidden px-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
            <MicPill input={voiceInput} className="pointer-events-auto shadow-window" />
          </div>
        )}
      </div>
    </MotionConfig>
  )
}
