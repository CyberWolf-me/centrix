// The research screen (Centrix v2): Centrix's canvas. Five windows (the map, a browser, the console,
// the findings board and the plan) and Centrix with its three cursors moving between them, all
// driven by the real run's events. The player (components/run/model.ts) only sets the pace:
// each step stays long enough to read, a backlog plays faster, and when the run is quiet (the
// model is thinking) Centrix says what it is thinking over, from what is already on screen, in a
// line that changes every few seconds; it never shows a step that did not happen. Aloud it
// says only clean sentences in the screen's language. A finished run opens on its end.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useEffect, useLayoutEffect, useMemo, useReducer, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { ArrowRight, Clock, FileCheck2, Globe, History, RotateCcw, Volume2, VolumeX } from 'lucide-react'
import { Centrix, type CentrixMood, CentrixSays } from '@/components/brand/centrix'
import { AgentCursor } from '@/components/brand/cursor'
import { Logo, Mark } from '@/components/brand/logo'
import { BrowserWindow } from '@/components/run/browser'
import { MapWindow } from '@/components/run/map-window'
import {
  type Beat,
  beatsOf,
  EMPTY,
  findings,
  host,
  reduce,
  SITE_COUNT_EVERY,
  SITE_COUNT_FROM,
  usePlayer,
  type WindowId,
  windowOf,
} from '@/components/run/model'
import { ConsoleWindow, FindingsWindow, type PlanRow, PlanWindow } from '@/components/run/windows'
import { api, type Lang, type LatLon, pick } from '@/lib/api'
import { useBusiness, useBusinessId, usePlan, useSite } from '@/lib/business'
import { useBusinessEvents } from '@/lib/events'
import { compactParts, count, number, tidy } from '@/lib/format'
import { LANGUAGES, useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { otherScript, speak, speakable, stop as stopVoice, useVoice, useVoiceLevel } from '@/lib/voice'
import i18n from 'i18next'

const RADIUS = 500
const MAX_COUNTED = 14
/** While Centrix thinks, its line changes this often, in ms. */
const WAIT_TURN = 6000

function useWide(): boolean {
  const query = '(min-width: 1024px)'
  const [wide, setWide] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const list = window.matchMedia(query)
    const change = () => setWide(list.matches)
    list.addEventListener('change', change)
    return () => list.removeEventListener('change', change)
  }, [])
  return wide
}

function clock(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

function LangSwitch() {
  const lang = useLang()
  return (
    <div className="flex rounded-full border border-line bg-white p-0.5 text-[0.75rem]">
      {LANGUAGES.map(([code, , short]) => (
        <button
          key={code}
          type="button"
          lang={code}
          onClick={() => void i18n.changeLanguage(code)}
          aria-pressed={lang === code}
          className={cn('rounded-full px-2.5 py-1 font-medium', lang === code ? 'bg-ink text-white' : 'text-quiet hover:text-ink')}
        >
          {short}
        </button>
      ))}
    </div>
  )
}

interface Point {
  x: number
  y: number
}

/** Centrix with its LED mouth moving while the voice plays. Kept small: the level changes often. */
function VoicedCentrix(props: Omit<React.ComponentProps<typeof Centrix>, 'voice'>) {
  const level = useVoiceLevel()
  return <Centrix {...props} voice={level > 0 ? level : undefined} />
}

export default function Run() {
  const { t } = useTranslation()
  const lang = useLang()
  const id = useBusinessId()
  const client = useQueryClient()
  const wide = useWide()
  const still = useReducedMotion() ?? false
  const fix = lang === 'uz' ? tidy : (text: string) => text

  const [events, dispatch] = useReducer(reduce, EMPTY)
  const latest = useQuery({ queryKey: ['run', id], queryFn: () => api.latestRun(id), staleTime: Infinity })
  const view = useBusiness(id)
  const site = useSite(id, RADIUS)
  const plan = usePlan(id)
  const types = useQuery({ queryKey: ['business-types'], queryFn: api.businessTypes, staleTime: Infinity })
  const typeName = view.data
    ? pick(view.data.business.type_names ?? types.data?.types.find((item) => item.key === view.data.business.business_type)?.names, lang)
    : ''
  const [target, setTarget] = useState<number | null>(null)

  useBusinessEvents(
    id,
    (event) => {
      dispatch(event)
      if (event.type === 'plan.section_saved' || event.type === 'run.finished') {
        void client.invalidateQueries({ queryKey: ['plan', id] })
      }
      if (event.type === 'run.finished') void client.invalidateQueries({ queryKey: ['business', id] })
      if (event.type === 'site.updated') void client.invalidateQueries({ queryKey: ['site', id] })
    },
    'start',
  )

  const known = latest.data?.run ?? null
  const followed = target ?? known?.id ?? null
  const run = events.runId !== null && events.runId === followed ? events : EMPTY
  const beats = useMemo(() => beatsOf(run), [run])
  const competitors = Math.min(site.data?.competitors?.items.length ?? 0, MAX_COUNTED)
  const openAtEnd = target === null && known !== null && known.status !== 'running'
  const voice = useVoice()
  // While Centrix says a line, its beat stays on screen (a little longer at most).
  const player = usePlayer(beats, run.status, competitors, openAtEnd, voice.on && voice.speaking)
  const replay = run.replay || Boolean(known?.replay && known.id === followed)
  // The run's own lines are in the language it was started in. On a screen in another
  // language Centrix uses its own words for them instead, and never reads them aloud.
  const runLang: Lang = run.lang ?? (known && known.id === followed ? known.language : lang)
  const foreign = run.runId !== null && runLang !== lang

  const start = useMutation({
    mutationFn: () => api.startRun(id, lang),
    onSuccess: (started) => {
      setTarget(started.id)
      void client.invalidateQueries({ queryKey: ['run', id] })
      player.restart()
    },
  })

  // When each beat appeared, for the console's timings.
  const times = useRef<number[]>([])
  useEffect(() => {
    if (player.index >= 0 && times.current[player.index] === undefined) times.current[player.index] = player.elapsed
  }, [player.index, player.elapsed])

  // ---------------------------------------------------------------- what is on screen

  const shown = player.index + 1
  const beat: Beat | null = player.index >= 0 ? beats[player.index] : null
  const inBeat = player.inBeat
  const visible = beats.slice(0, shown)
  const browserBeat = [...visible].reverse().find((b) => windowOf(b.type) === 'browser') ?? null
  const lastWindow = [...visible].reverse().map((b) => windowOf(b.type)).find(Boolean) ?? null
  const active: WindowId | null = player.ended ? null : (beat && windowOf(beat.type)) || lastWindow
  const flying = !!beat && (beat.type === 'fact' || beat.type === 'stat') && !still
  const landed = !flying || inBeat > 1500
  const board = findings(beats, landed ? shown : shown - 1)
  const freshKey = beat && ['fact', 'stat', 'calc', 'site'].includes(beat.type) && landed ? (board[0]?.key ?? null) : null

  // The map: counting competitors during the site beat; everything once it is past.
  const siteIndex = beats.findIndex((b) => b.type === 'site')
  const counting = beat?.type === 'site'
  const reveal = counting
    ? Math.max(0, Math.floor((inBeat - SITE_COUNT_FROM) / SITE_COUNT_EVERY) + 1)
    : siteIndex >= 0 && player.index < siteIndex
      ? 0
      : 999

  // The plan: sections as the run writes and checks them.
  const savedNow = new Map<string, number>()
  for (const b of visible) if (b.type === 'saved' && b.saved) savedNow.set(b.saved.section, b.saved.checked)
  const writingNow = beat?.type === 'write' ? beat.act?.section : undefined
  const rows: PlanRow[] = (plan.data?.sections ?? []).map((s) => ({
    id: s.id,
    title: fix(s.title),
    state: savedNow.has(s.id) ? 'saved' : writingNow === s.id ? 'writing' : 'pending',
    checked: savedNow.get(s.id) ?? 0,
    text: s.narrative?.markdown ? fix(s.narrative.markdown.replace(/[#*_>`-]/g, '').split('\n').find((l) => l.trim()) ?? '') : null,
  }))

  // The top bar's counters, from what is on screen.
  const sources = new Set(
    visible
      .filter((b) => b.type === 'page' || b.type === 'stat' || b.type === 'fact')
      .map((b) => b.act?.fact?.url ?? b.act?.url ?? b.key),
  ).size
  const checked = [...savedNow.values()].reduce((sum, n) => sum + n, 0)
  const stepAt = beat?.step ?? (player.ended ? 'check' : null)

  // What Centrix says, and how it looks.
  const businessName = view.data ? fix(pick(view.data.business.place, lang)).split(',')[0] : ''
  // While the model thinks, Centrix says what it is thinking over (from what is on screen), and
  // the line changes every few seconds: never one "still thinking" on repeat.
  const waitLines = ((): string[] => {
    const counts = { sources: number(sources), figures: number(board.length), done: number(savedNow.size), total: number(rows.length) }
    const type = beat?.type
    if (beat?.step === 'write' || type === 'write' || type === 'saved')
      return [t('run.wait.draft.1'), ...(rows.length ? [t('run.wait.draft.2', counts)] : []), t('run.wait.draft.3')]
    if (type === 'open' || type === 'page' || type === 'failed') return [t('run.wait.page.1'), t('run.wait.page.2')]
    if (type === 'search' || type === 'results') return [t('run.wait.results.1'), t('run.wait.results.2')]
    return [t('run.wait.think.1'), ...(sources + board.length ? [t('run.wait.think.2', counts)] : []), t('run.wait.think.3')]
  })()
  const waitTurn = Math.floor(player.waited / WAIT_TURN)
  const say = ((): string => {
    if (player.ended) return run.status === 'done' ? t('run.say.done') : t('run.say.stopped')
    if (!beat) return t('run.say.start')
    if (player.waiting) return beat.step === 'check' ? t('run.say.finishing') : waitLines[waitTurn % waitLines.length]
    const act = beat.act
    switch (beat.type) {
      case 'site':
      case 'note':
      case 'calc':
        return foreign ? t(`run.say.${beat.type}.any`) : fix(act!.text)
      case 'search':
        // A query in another alphabet stays in the browser window; Centrix says it plainly.
        return otherScript(act!.query ?? act!.text, lang) ? t('run.voice.search') : t('run.say.search', { q: act!.query ?? act!.text })
      case 'results':
        return act!.results?.length ? t('run.say.results', { n: act!.results.length }) : t('run.say.noresults')
      case 'open':
        return t('run.say.open', { site: act!.domain ?? host(act!.url) })
      case 'page':
        return t('run.say.page', { site: act!.domain ?? host(act!.url) })
      case 'stat': {
        const place = foreign ? undefined : (act!.figures?.[0] as { place?: string } | undefined)?.place
        return t('run.say.stat', { place: fix(place ?? businessName) })
      }
      case 'fact':
        return foreign ? t('run.voice.fact') : t('run.say.fact', { label: fix(act!.fact?.label ?? act!.text) })
      case 'failed':
        return t('run.say.failed')
      case 'write': {
        // The section's title in the screen's language (the plan), else as the run named it.
        const title = rows.find((r) => r.id === act!.section)?.title ?? (foreign ? '' : fix(act!.title ?? act!.section ?? ''))
        return title ? t('run.say.write', { title }) : t('run.say.finishing')
      }
      case 'saved': {
        const title = rows.find((r) => r.id === beat.saved!.section)?.title ?? beat.saved!.section
        return t('run.say.saved', { title, n: number(beat.saved!.checked) })
      }
    }
  })()
  const mood: CentrixMood = player.ended
    ? run.status === 'done'
      ? 'celebrate'
      : 'sleep'
    : !beat
      ? 'idle'
      : player.waiting
        ? 'think'
        : ({ site: 'search', search: 'search', results: 'search', open: 'read', page: 'read', stat: 'read', fact: 'happy', failed: 'think', calc: 'count', write: 'write', saved: 'write', note: 'think' } as const)[beat.type]

  // ---------------------------------------------------------------- positions on the canvas

  const canvas = useRef<HTMLDivElement>(null)
  const project = useRef<((p: LatLon) => Point) | null>(null)
  const [spots, setSpots] = useState<Record<string, Point & { w?: number; h?: number }>>({})
  const [cameraTick, setCameraTick] = useState(0)
  const lastCamera = useRef(0)
  const onProject = (fn: (p: LatLon) => Point) => {
    project.current = fn
    const now = Date.now()
    if (now - lastCamera.current > 250) {
      lastCamera.current = now
      setCameraTick(now)
    }
  }
  const measureKey = `${player.index}:${landed}:${reveal}:${cameraTick}:${wide}:${rows.length}`
  useLayoutEffect(() => {
    const root = canvas.current
    if (!root || !wide) return
    const measure = () => {
      const base = root.getBoundingClientRect()
      const at = (selector: string, dx = 0.5, dy = 0.5) => {
        const el = root.querySelector(selector)
        if (!el) return null
        const r = el.getBoundingClientRect()
        if (!r.width && !r.height) return null
        return { x: r.left - base.left + r.width * dx, y: r.top - base.top + r.height * dy, w: r.width, h: r.height }
      }
      const out: Record<string, Point & { w?: number; h?: number }> = {}
      for (const w of ['map', 'browser', 'console', 'findings', 'plan']) {
        const r = at(`[data-window="${w}"]`, 0, 0)
        if (r) out[w] = r
      }
      for (const a of ['browser-url', 'browser-search', 'browser-result', 'browser-figure', 'findings-top', 'plan-writing']) {
        const r = at(`[data-anchor="${a}"]`, a === 'browser-url' || a === 'browser-search' ? 0.35 : 0.5)
        if (r) out[a] = r
      }
      const items = site.data?.competitors?.items ?? []
      const target = items[Math.min(reveal, items.length) - 1]
      if (counting && target && project.current && out.map) {
        const p = project.current(target)
        out.rival = { x: out.map.x + p.x, y: out.map.y + 36 + p.y }
      }
      out.canvas = { x: base.width, y: base.height }
      setSpots(out)
    }
    measure()
    const timer = window.setTimeout(measure, 450)
    window.addEventListener('resize', measure)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('resize', measure)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [measureKey])

  const home = (w: string, fx: number, fy: number): Point | null => {
    const r = spots[w]
    return r && r.w && r.h ? { x: r.x + r.w * fx, y: r.y + r.h * fy } : null
  }
  const type = beat?.type
  // A cursor's label hangs to its right: keep it on the canvas.
  const fit = (p: Point | null | false | undefined): Point | null =>
    p ? { x: Math.min(p.x, (spots.canvas?.x ?? 9999) - 150), y: Math.min(p.y, (spots.canvas?.y ?? 9999) - 30) } : null
  const scout: Point | null = fit(
    (type === 'site' && (spots.rival ?? home('map', 0.5, 0.5))) ||
    (type === 'search' && spots['browser-search']) ||
    (type === 'results' && spots['browser-result']) ||
    ((type === 'open' || type === 'failed') && spots['browser-url']) ||
    ((type === 'page' || type === 'fact' || type === 'stat') && (spots['browser-figure'] ?? home('browser', 0.45, 0.45))) ||
    home(lastWindow === 'map' ? 'map' : 'browser', 0.82, 0.18),
  )
  const analyst: Point | null = fit(
    ((type === 'calc' || ((type === 'fact' || type === 'stat') && landed)) && spots['findings-top']) || home('findings', 0.62, 0.12),
  )
  const writer: Point | null = fit(
    ((type === 'write' || type === 'saved') && (spots['plan-writing'] ?? home('plan', 0.5, 0.4))) || home('plan', 0.6, 0.12),
  )
  const centrixAt: Point | null = (() => {
    const w = active ?? 'browser'
    const r = spots[w]
    if (!r || !r.w || !r.h) return null
    // Beside the window Centrix works in, on the side that has room.
    // Low in the window so it never covers a header; the bubble opens to the right.
    const right = w === 'map' || w === 'console'
    return { x: right ? r.x + r.w - 40 : r.x + 28, y: r.y + r.h - 64 }
  })()

  // ---------------------------------------------------------------- mobile tabs

  const [pinned, setPinned] = useState<WindowId | null>(null)
  const phoneWindow: WindowId = pinned ?? active ?? 'map'
  const tabs = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const tab = tabs.current?.querySelector<HTMLElement>(`[data-tab="${phoneWindow}"]`)
    const row = tabs.current
    if (tab && row) row.scrollTo({ left: tab.offsetLeft - row.clientWidth / 2 + tab.clientWidth / 2, behavior: 'smooth' })
  }, [phoneWindow])

  // ---------------------------------------------------------------- render

  const loading = latest.isPending
  const idle = !loading && known === null && target === null
  const finale = player.ended

  // Centrix says what its bubble shows. A line that comes while another plays waits, and a
  // newer one replaces it (lib/voice.ts), so the voice never runs far behind the screen.
  // A finished run opens on its end: no greeting while its events are still arriving.
  const silent = loading || idle || (openAtEnd && beats.length === 0) || player.opening
  // Aloud, Centrix says less than its bubble shows, and only clean sentences in the screen's
  // language: a search query or a site's address is never read out (a plain line stands in),
  // small steps pass in silence, and a line just said is not said again.
  const spoken = ((): string => {
    if (finale || !beat) return say
    if (player.waiting) return beat.step === 'check' || waitTurn % 2 === 0 ? say : ''
    switch (beat.type) {
      case 'search':
        return t('run.voice.search')
      case 'page':
        return t('run.voice.page')
      case 'results':
      case 'open':
      case 'saved':
        return ''
      case 'fact':
        return speakable(say, lang) ? say : t('run.voice.fact')
      default:
        return speakable(say, lang) ? say : ''
    }
  })()
  // The tone follows Centrix's mood; a new line is spoken only when the words change.
  const moodNow = useRef(mood)
  moodNow.current = mood
  const lastSpoken = useRef('')
  useEffect(() => {
    if (!voice.available || !voice.on || silent || !spoken || spoken === lastSpoken.current) return
    lastSpoken.current = spoken
    speak(spoken, lang, moodNow.current)
  }, [spoken, lang, voice.available, voice.on, silent])
  useEffect(() => () => stopVoice(), [])

  const windows = {
    map: (cls: string, compact = false) => (
      <MapWindow
        lang={lang}
        site={site.data}
        counting={counting}
        reveal={reveal}
        active={active === 'map'}
        compact={compact}
        onProject={onProject}
        className={cls}
      />
    ),
    browser: (cls: string) => (
      <BrowserWindow beat={browserBeat} inBeat={browserBeat === beat ? inBeat : 99_999} active={active === 'browser'} waiting={player.waiting} className={cls} />
    ),
    console: (cls: string) => (
      <ConsoleWindow
        beats={beats}
        shown={shown}
        times={times.current}
        steps={run.steps}
        step={stepAt}
        waiting={player.waiting}
        waited={player.waited}
        titles={Object.fromEntries(rows.map((row) => [row.id, row.title]))}
        finished={finale && run.status === 'done'}
        active={active === 'console'}
        className={cls}
      />
    ),
    findings: (cls: string) => <FindingsWindow items={board} lang={lang} freshKey={freshKey} active={active === 'findings'} className={cls} />,
    plan: (cls: string) => (
      <PlanWindow
        doc={t('run.plan.doc', { what: view.data ? fix([typeName, pick(view.data.business.place, lang)].filter(Boolean).join(', ')) : '' })}
        rows={rows}
        active={active === 'plan'}
        className={cls}
      />
    ),
  }

  const progress = finale ? 1 : beats.length ? Math.min(0.96, (['read', 'market', 'write', 'check'].indexOf(stepAt ?? 'read') + Math.min(1, shown / Math.max(beats.length, 1))) / 4) : 0
  const flyFrom = spots['browser-figure']
  const flyTo = spots['findings-top']

  return (
    <div className="flex min-h-dvh flex-col bg-frost text-ink lg:h-dvh lg:overflow-hidden">
      <h1 className="sr-only">{t('run.heading')}</h1>
      <header className="relative z-30 flex h-14 shrink-0 items-center gap-3 border-b border-line bg-white/90 px-3 backdrop-blur sm:px-5">
        <Link to="/" className="rounded-lg" aria-label="Centrix">
          <Logo className="hidden sm:inline-flex" />
          <Mark className="sm:hidden" />
        </Link>
        <div className="hidden min-w-0 items-center gap-2 md:flex">
          <span className="truncate text-[0.85rem] font-medium">{t('run.heading')}</span>
          {replay && (
            <span title={t('run.replay.title')} className="inline-flex shrink-0 items-center gap-1 rounded-full bg-cloud px-2.5 py-1 text-[0.72rem] text-quiet ring-1 ring-line">
              <History className="size-3" aria-hidden="true" />
              {t('run.replay')}
            </span>
          )}
          {!replay && run.status === 'running' && (
            <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-violet-wash px-2.5 py-1 text-[0.72rem] font-medium text-violet-ink">
              <span className="size-1.5 animate-pulse rounded-full bg-violet" />
              {t('run.live')}
            </span>
          )}
          {foreign && (
            <span className="inline-flex shrink-0 items-center rounded-full bg-cloud px-2.5 py-1 text-[0.72rem] text-quiet ring-1 ring-line">
              {t('run.otherLang', { language: LANGUAGES.find(([code]) => code === runLang)?.[1] ?? runLang })}
            </span>
          )}
        </div>
        <div className="ml-auto flex items-center gap-3 sm:gap-5">
          <dl className="flex items-center gap-3 text-[0.75rem] sm:gap-5">
            <div className="flex items-center gap-1.5" title={t('run.stat.elapsed')}>
              <Clock className="size-3.5 text-quiet" aria-hidden="true" />
              <dt className="sr-only">{t('run.stat.elapsed')}</dt>
              <dd className="num font-medium">{clock(player.elapsed)}</dd>
            </div>
            <div className="flex items-center gap-1.5" title={t('run.stat.sources')}>
              <Globe className="size-3.5 text-quiet" aria-hidden="true" />
              <dt className="hidden text-quiet xl:block">{t('run.stat.sources')}</dt>
              <dd className="num font-medium">{number(sources)}</dd>
            </div>
            <div className="flex items-center gap-1.5" title={t('run.stat.figures')}>
              <FileCheck2 className="size-3.5 text-quiet" aria-hidden="true" />
              <dt className="hidden text-quiet xl:block">{t('run.stat.figures')}</dt>
              <dd className="num font-medium">{number(checked)}</dd>
            </div>
          </dl>
          {voice.available && (
            <button
              type="button"
              onClick={voice.toggle}
              aria-pressed={voice.on}
              aria-label={t('run.voice')}
              title={t(voice.on ? 'run.voice.mute' : 'run.voice.unmute')}
              className={cn(
                'grid size-8 shrink-0 place-items-center rounded-full border border-line bg-white hover:text-ink',
                voice.on ? 'text-ink' : 'text-quiet',
              )}
            >
              {voice.on ? (
                <Volume2 className={cn('size-4', voice.speaking && 'text-violet')} aria-hidden="true" />
              ) : (
                <VolumeX className="size-4" aria-hidden="true" />
              )}
            </button>
          )}
          <LangSwitch />
          {!finale && !idle && (
            <Link to={`/b/${id}`} className="hidden rounded-full px-3 py-1.5 text-[0.78rem] font-medium text-quiet hover:bg-cloud hover:text-ink sm:inline-flex">
              {t('run.skip')}
            </Link>
          )}
        </div>
        <div className="absolute inset-x-0 bottom-0 h-[2px] bg-transparent">
          <div className="h-full bg-gradient-to-r from-brand to-violet transition-[width] duration-700" style={{ width: `${progress * 100}%` }} />
        </div>
      </header>

      {wide ? (
        <main ref={canvas} className="dotgrid relative min-h-0 flex-1 p-4">
          <div className="grid h-full grid-cols-12 grid-rows-[minmax(0,1.18fr)_minmax(0,1fr)] gap-4">
            {windows.map('col-span-5')}
            {windows.browser('col-span-7')}
            {windows.console('col-span-4')}
            {windows.findings('col-span-4')}
            {windows.plan('col-span-4')}
          </div>

          {/* The figure flies from the page to the findings board. */}
          <AnimatePresence>
            {flying && flyFrom && flyTo && inBeat > 700 && inBeat < 1600 && beat && (
              <motion.div
                key={beat.key}
                className="pointer-events-none absolute top-0 left-0 z-30 rounded-lg bg-violet px-2.5 py-1 text-[0.85rem] font-semibold text-white shadow-lift"
                initial={{ x: flyFrom.x - 30, y: flyFrom.y - 14, scale: 1, opacity: 1 }}
                animate={{ x: flyTo.x - 30, y: flyTo.y - 14, scale: 0.85, opacity: 0.9 }}
                exit={{ opacity: 0, transition: { duration: 0.12 } }}
                transition={{ duration: 0.8, ease: [0.4, 0, 0.2, 1] }}
              >
                {beat.type === 'fact'
                  ? (beat.act?.fact?.figure && !otherScript(beat.act.fact.figure, lang) ? beat.act.fact.figure : number(beat.act?.fact?.value ?? 0))
                  : (() => {
                      const f = beat.act?.figures?.[0]
                      return f ? number(f.value, f.value < 1000 && !Number.isInteger(f.value) ? 1 : 0) : ''
                    })()}
              </motion.div>
            )}
          </AnimatePresence>

          {/* The three cursors. */}
          {!idle && !finale && (
            <div className="pointer-events-none absolute inset-0 z-20">
              {scout && <AgentCursor role="scout" label={t('money.cursor.scout')} x={scout.x} y={scout.y} />}
              {analyst && <AgentCursor role="analyst" label={t('money.cursor.analyst')} x={analyst.x} y={analyst.y} className={cn(!(type === 'calc' || type === 'fact' || type === 'stat') && 'opacity-60')} />}
              {writer && <AgentCursor role="writer" label={t('money.cursor.writer')} x={writer.x} y={writer.y} className={cn(!(type === 'write' || type === 'saved') && 'opacity-60')} />}
            </div>
          )}

          {/* Centrix and what it says. */}
          {!idle && !finale && centrixAt && (
            <div
              className="pointer-events-none absolute top-0 left-0 z-20 flex items-end gap-2 transition-transform duration-[1100ms] ease-[cubic-bezier(0.22,1,0.36,1)]"
              style={{ transform: `translate(${centrixAt.x - 40}px, ${centrixAt.y - 60}px)` }}
            >
              <VoicedCentrix mood={mood} size={76} label="Centrix" />
              <AnimatePresence mode="wait">
                <motion.div
                  key={say}
                  initial={still ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.25 }}
                  className="mb-10 w-max max-w-[19rem]"
                  data-say={say}
                  data-spoken={spoken}
                >
                  <CentrixSays tail="left" className="text-[0.84rem]">
                    {say}
                  </CentrixSays>
                </motion.div>
              </AnimatePresence>
            </div>
          )}
          <p className="pointer-events-none absolute right-5 bottom-1 text-[0.66rem] text-quiet/80">{t('run.disclaimer')}</p>
        </main>
      ) : (
        <main ref={canvas} className="dotgrid flex flex-1 flex-col gap-3 px-3 pt-3 pb-6">
          <div ref={tabs} className="relative flex gap-1 overflow-x-auto rounded-full bg-white p-1 ring-1 ring-line [scrollbar-width:none]">
            {(['map', 'browser', 'console', 'findings', 'plan'] as WindowId[]).map((w) => (
              <button
                key={w}
                type="button"
                data-tab={w}
                onClick={() => setPinned(pinned === w ? null : w)}
                aria-pressed={phoneWindow === w}
                className={cn(
                  'relative shrink-0 rounded-full px-3 py-1.5 text-[0.75rem] font-medium',
                  phoneWindow === w ? 'bg-ink text-white' : 'text-quiet',
                )}
              >
                {t(`run.win.${w}`)}
                {active === w && phoneWindow !== w && <span className="absolute top-1 right-1 size-1.5 rounded-full bg-violet" />}
              </button>
            ))}
          </div>
          {pinned && (
            <button type="button" onClick={() => setPinned(null)} className="self-start text-[0.75rem] font-medium text-violet-ink">
              {t('run.follow')}
            </button>
          )}
          <div className="flex h-[52svh] min-h-[320px] flex-col">{windows[phoneWindow]('h-full', true)}</div>
          {!idle && !finale && (
            <div className="flex items-start gap-2" data-say={say} data-spoken={spoken}>
              <VoicedCentrix mood={mood} size={52} label="Centrix" className="shrink-0" />
              <CentrixSays tail="left" className="text-[0.85rem]">
                {say}
              </CentrixSays>
            </div>
          )}
          {replay && (
            <span className="inline-flex items-center gap-1 self-start rounded-full bg-white px-2.5 py-1 text-[0.72rem] text-quiet ring-1 ring-line">
              <History className="size-3" aria-hidden="true" />
              {t('run.replay')}
            </span>
          )}
          {!finale && !idle && (
            <Link to={`/b/${id}`} className="self-start text-[0.8rem] font-medium text-quiet underline underline-offset-4">
              {t('run.skip')}
            </Link>
          )}
          <p className="text-[0.66rem] text-quiet">{t('run.disclaimer')}</p>
        </main>
      )}

      {/* Idle: nothing has run yet. */}
      {idle && (
        <Overlay>
          <Centrix mood="idle" size={96} label="Centrix" className="mx-auto" />
          <h2 className="mt-4 text-center text-[1.6rem] font-semibold">{t('run.idle.title')}</h2>
          <p className="mt-2 text-center text-quiet">{t('run.idle.lead')}</p>
          <div className="mt-6 flex justify-center">
            <button
              type="button"
              onClick={() => start.mutate()}
              disabled={start.isPending}
              className="inline-flex items-center gap-2 rounded-full bg-brand px-6 py-3 font-semibold text-on-brand shadow-cta hover:bg-brand-hover disabled:opacity-60"
            >
              {t('run.idle.start')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </button>
          </div>
        </Overlay>
      )}

      {/* The end: the report is ready (or the run could not finish). */}
      {finale && (
        <Overlay>
          {run.status === 'done' ? (
            <Finale
              businessId={id}
              view={view.data}
              competitors={site.data?.competitors?.count ?? null}
              sources={sources}
              checked={checked}
              elapsed={run.seconds !== null ? run.seconds * 1000 : player.elapsed}
              onReplay={() => {
                times.current = []
                player.restart()
              }}
            />
          ) : (
            <>
              <Centrix mood="sleep" size={84} label="Centrix" className="mx-auto" />
              <h2 className="mt-4 text-center text-[1.5rem] font-semibold">{t('run.failed.title')}</h2>
              <p className="mt-2 text-center text-quiet">{t('run.failed.lead')}</p>
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <button type="button" onClick={() => start.mutate()} className="inline-flex items-center gap-2 rounded-full bg-ink px-5 py-2.5 font-medium text-white">
                  <RotateCcw className="size-4" aria-hidden="true" />
                  {t('run.failed.retry')}
                </button>
                <Link to={`/b/${id}`} className="rounded-full px-5 py-2.5 font-medium ring-1 ring-line">
                  {t('run.failed.open')}
                </Link>
              </div>
            </>
          )}
        </Overlay>
      )}
    </div>
  )
}

function Overlay({ children }: { children: React.ReactNode }) {
  const still = useReducedMotion() ?? false
  return (
    <div className="fixed inset-0 z-40 grid place-items-center bg-frost/55 p-4 backdrop-blur-[3px]">
      <motion.div
        role="dialog"
        aria-modal="false"
        initial={still ? false : { opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
        className="w-full max-w-[34rem] rounded-[22px] border border-line bg-white p-7 shadow-panel"
      >
        {children}
      </motion.div>
    </div>
  )
}

function Finale({
  businessId,
  view,
  competitors,
  sources,
  checked,
  elapsed,
  onReplay,
}: {
  businessId: string
  view: ReturnType<typeof useBusiness>['data']
  competitors: number | null
  sources: number
  checked: number
  elapsed: number
  onReplay: () => void
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const model = view?.results.model
  const expected = model?.scenarios.find((s) => s.name === 'expected')
  const profit = expected ? compactParts(expected.profit_after_loan, lang) : null
  const tiles = [
    profit && { label: t('run.done.profit'), value: profit.text, unit: profit.unit },
    model?.break_even_customers_per_day != null && {
      label: t('run.done.breakEven'),
      value: count(Math.round(model.break_even_customers_per_day * 10) / 10),
      unit: t('run.unit.perDay'),
    },
    competitors !== null && { label: t('run.done.competitors'), value: number(competitors), unit: `${number(500)} ${t('run.unit.m')}` },
    { label: t('run.done.time'), value: clock(elapsed), unit: '' },
  ].filter(Boolean) as { label: string; value: string; unit: string }[]
  return (
    <>
      <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:gap-4">
        <Centrix mood="celebrate" size={84} label="Centrix" className="shrink-0" />
        <div>
          <h2 className="text-[1.7rem] leading-tight font-semibold">{t('run.done.title')}</h2>
          <p className="mt-1 text-[0.9rem] text-quiet">{t('run.done.lead', { sources: number(sources), figures: number(checked) })}</p>
        </div>
      </div>
      <dl className="mt-5 grid grid-cols-2 gap-2.5">
        {tiles.map((tile) => (
          <div key={tile.label} className="rounded-xl bg-cloud px-3.5 py-3 ring-1 ring-line">
            <dt className="text-[0.72rem] text-quiet">{tile.label}</dt>
            <dd className="mt-1 flex items-baseline gap-1">
              <span className="figure text-[1.45rem] font-semibold">{tile.value}</span>
              <span className="text-[0.72rem] text-quiet">{tile.unit}</span>
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Link
          to={`/b/${businessId}`}
          className="inline-flex items-center gap-2 rounded-full bg-brand px-6 py-3 font-semibold text-on-brand shadow-cta hover:bg-brand-hover"
        >
          {t('run.done.open')}
          <ArrowRight className="size-4" aria-hidden="true" />
        </Link>
        <button type="button" onClick={onReplay} className="inline-flex items-center gap-1.5 rounded-full px-4 py-2.5 text-[0.9rem] font-medium text-quiet hover:bg-cloud hover:text-ink">
          <RotateCcw className="size-4" aria-hidden="true" />
          {t('run.done.again')}
        </button>
      </div>
      <p className="mt-4 text-[0.7rem] text-quiet">{t('run.disclaimer')}</p>
    </>
  )
}
