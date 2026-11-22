// The money review (/w/:id/run): Centrix's desk. Six windows on the dot field (the statement, a
// browser, the offers, tax and figures, the proposals, the practice bank) and Centrix with its
// three cursors moving between them, all driven by the run's events. The player
// (components/canvas/model.ts) only sets the pace. When the run ends the proposals stay on the
// desk: the visitor holds to approve one and watches the practice bank carry it out.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useEffect, useLayoutEffect, useMemo, useReducer, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowRight, Building2, Clock, FileText, Globe, History, Landmark, Lightbulb, ListChecks, type LucideIcon, Rows3, RotateCcw, Scale, SkipForward, Volume2, VolumeX } from 'lucide-react'
import { AgentCursor } from '@/components/brand/cursor'
import { Logo, Mark } from '@/components/brand/logo'
import { Centrix, type CentrixMood, CentrixSays } from '@/components/brand/centrix'
import { BankWindow } from '@/components/canvas/bank'
import { FiguresWindow } from '@/components/canvas/figures'
import { type Beat, beatsOf, EMPTY, type Feed, FLY_FROM, FLY_LANDS, PAGE_OPENS, reduce, reviewAt, type Step, STEP_ORDER, usePlayer, type WindowId, windowOf } from '@/components/canvas/model'
import { OffersWindow } from '@/components/canvas/offers'
import { ProposalsWindow } from '@/components/canvas/proposals'
import { StatementWindow } from '@/components/canvas/statement'
import { StepTrack } from '@/components/canvas/steps'
import { BrowserWindow } from '@/components/run/browser'
import { useReviewFixture } from '@/dev/use-review-fixture'
import type { Lang } from '@/lib/api'
import { type ReviewEvent, useBusinessEvents } from '@/lib/events'
import { money, number, percent, tidy } from '@/lib/format'
import { LANGUAGES, useLang } from '@/lib/i18n'
import { actionIn, moneyApi, proposalIn, type Proposal } from '@/lib/money'
import { fits, rate } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import { speak, stop as stopVoice, useVoice, useVoiceLevel } from '@/lib/voice'
import i18n from 'i18next'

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

function elapsedClock(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

function LangSwitch() {
  const lang = useLang()
  return (
    <div className="flex shrink-0 rounded-full border border-line bg-white p-0.5 text-[0.75rem]">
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

/** Centrix with its mouth moving while the voice plays. Kept small: the level changes often. */
function VoicedCentrix(props: Omit<React.ComponentProps<typeof Centrix>, 'voice'>) {
  const level = useVoiceLevel()
  return <Centrix {...props} voice={level > 0 ? level : undefined} />
}

interface Point {
  x: number
  y: number
}
interface Box extends Point {
  w: number
  h: number
}

const TABS: WindowId[] = ['statement', 'browser', 'offers', 'figures', 'proposals', 'bank']
/** On a phone the windows are tabs along the bottom edge, like any app's. */
const TAB_ICONS: Record<WindowId, LucideIcon> = { statement: FileText, browser: Globe, offers: Landmark, figures: Scale, proposals: Lightbulb, bank: Building2 }
/** What the cursors and Centrix aim at: a name, where to find it, and nothing else. */
const ANCHORS: [name: string, selector: string][] = [
  ['row', '[data-anchor="statement-row"]'],
  ['search', '[data-anchor="browser-search"]'],
  ['url', '[data-anchor="browser-url"]'],
  ['figure', '[data-anchor="browser-figure"]'],
  ['next', '[data-anchor="offers-next"]'],
  ['invest', '[data-anchor="invest-fresh"]'],
  ['calc', '[data-anchor="calc-fresh"]'],
  ['tax', '[data-anchor="tax-fresh"]'],
  ['proposal', '[data-anchor="proposal-fresh"]'],
  ['step', '[data-window="bank"] [data-anchor="action-step"]'],
  ['receipt', '[data-window="bank"] [data-anchor="bank-receipt"]'],
]

const MOOD: Record<Beat['type'], CentrixMood> = {
  scan: 'read',
  classify: 'think',
  recurring: 'happy',
  ask: 'listen',
  search: 'search',
  read: 'read',
  offer: 'happy',
  invest: 'happy',
  calc: 'count',
  tax: 'count',
  propose: 'write',
  note: 'think',
}

export default function Canvas() {
  const { t } = useTranslation()
  const lang = useLang()
  const id = useParams().id as string
  const [search] = useSearchParams()
  const client = useQueryClient()
  const wide = useWide()
  const still = useReducedMotion() ?? false
  const fix = lang === 'uz' ? tidy : (text: string) => text

  // ---------------------------------------------------------------- where the events come from

  // In a dev build the address can ask for the built-in run (src/dev) instead of the server's.
  const local = import.meta.env.DEV && search.get('fixture') === '1'
  const speed = local ? Math.min(20, Math.max(0.5, Number(search.get('speed')) || 1)) : 1
  const fixture = useReviewFixture(local, lang)
  const [live, dispatch] = useReducer(reduce, EMPTY)
  const workspace = useQuery({
    queryKey: ['workspace', id, lang],
    queryFn: () => moneyApi.workspace(id, lang),
    enabled: !local,
    staleTime: Infinity,
  })
  const [target, setTarget] = useState<number | null>(null)
  useBusinessEvents<ReviewEvent>(
    local ? undefined : id,
    (event) => {
      dispatch(event)
      if (event.type === 'run.finished' || event.type === 'bank.updated') void client.invalidateQueries({ queryKey: ['workspace', id] })
    },
    'start',
  )

  const known = workspace.data?.run ?? null
  const followed = target ?? known?.id ?? null
  const fixtureFeed = fixture.feed
  // While the same review is being made behind the screen in another language, what is on
  // screen stays (`held`), and `next` is the run that takes its place.
  const [held, setHeld] = useState<Feed | null>(null)
  const [next, setNext] = useState<number | null>(null)
  const feed: Feed = useMemo(() => {
    const shown = held ?? (local ? fixtureFeed : live.runId !== null && (followed === null || live.runId === followed) ? live : { ...EMPTY, accounts: live.accounts })
    // Proposals and actions carry their words in every language: the screen's is shown.
    return { ...shown, proposals: shown.proposals.map((p) => proposalIn(p, lang)), actions: shown.actions.map((a) => actionIn(a, lang)) }
  }, [held, local, fixtureFeed, live, followed, lang])
  const beats = useMemo(() => beatsOf(feed), [feed])
  const openAtEnd = !local && target === null && known !== null && known.status !== 'running'
  const voice = useVoice()
  // While Centrix says a beat's line, that beat stays on screen (a little longer at most).
  const [said, setSaid] = useState<{ text: string; key: string | null }>({ text: '', key: null })
  const player = usePlayer(beats, feed.status, openAtEnd, voice.on && voice.speaking ? said.key : null, speed)

  const backlog = beats.length - player.started
  const { pump, ready, released } = fixture
  useEffect(() => {
    if (local && ready && backlog <= 1) pump()
  }, [local, ready, backlog, released, pump])

  const start = useMutation({
    // `false` asks for a fresh review where a recorded one would be replayed.
    mutationFn: (replay?: boolean) => moneyApi.startRun(id, lang, replay),
    onSuccess: (run) => {
      setTarget(run.id)
      void client.invalidateQueries({ queryKey: ['workspace', id] })
      player.restart()
    },
  })

  // One language on the desk, and nothing starts over. Proposals and actions change language
  // on the spot. The review's own lines were written in one language, so for a recorded review
  // (free to make) the same review is made behind the screen in the new language, and the
  // screen goes on from where it was. A live AI review is left as it was written.
  const written = feed.lang ?? (known && feed.runId === known.id ? (known.language ?? null) : null)
  const otherLanguage = !local && feed.replay && written !== null && written !== lang
  const swapping = useRef(false)
  useEffect(() => {
    if (!otherLanguage || swapping.current) return
    swapping.current = true
    setHeld(feed)
    const finished = async () => {
      for (let i = 0; i < 80; i++) {
        const { run } = await moneyApi.latestRun(id)
        if (!run || run.status !== 'running') return
        await new Promise((resolve) => setTimeout(resolve, 250))
      }
    }
    void (async () => {
      try {
        await moneyApi.skipRun(id)
        await finished()
        const run = await moneyApi.startRun(id, lang, true)
        await moneyApi.skipRun(id)
        await finished()
        setNext(run.id)
      } catch {
        setHeld(null)
        swapping.current = false
      }
    })()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [otherLanguage, lang])
  const shownSoFar = player.ended ? Number.MAX_SAFE_INTEGER : Math.max(1, player.started)
  useEffect(() => {
    if (next === null || live.runId !== next || live.status === 'running') return
    setTarget(next)
    setNext(null)
    setHeld(null)
    player.restart(shownSoFar)
    swapping.current = false
    void client.invalidateQueries({ queryKey: ['workspace', id] })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [next, live.runId, live.status])

  // "Skip": the server finishes the review at once (same work, no pacing), then the app opens
  // with its suggestions in place.
  const navigate = useNavigate()
  const skip = useMutation({
    mutationFn: async () => {
      if (local) return
      // Not started yet: start it, then skip it at once.
      const { run: latest } = await moneyApi.latestRun(id)
      if (!latest) await moneyApi.startRun(id, lang)
      await moneyApi.skipRun(id)
      // A recorded review is over at once; a live one still has the model's work to do (up to
      // a minute and a half), and the app must not open before its suggestions are in.
      for (let i = 0; i < 300; i++) {
        const { run } = await moneyApi.latestRun(id)
        if (!run || run.status !== 'running') break
        await new Promise((resolve) => setTimeout(resolve, 400))
      }
      await client.invalidateQueries({ queryKey: ['workspace', id] })
    },
    onSettled: () => {
      stopVoice()
      navigate(`/w/${id}`)
    },
  })

  // ---------------------------------------------------------------- what is on screen

  // The work goes on side by side; `beat` is the one Centrix talks about, and each lane (the
  // statement, the web, the figures, the taxes, the proposals) has its own newest beat.
  const beat: Beat | null = player.lead
  const type = beat?.type
  const ended = player.ended
  const lanes = player.lanes
  const view = reviewAt(beats, player.ages, player.latest, still, wide)
  const lastWindow =
    [...beats]
      .reverse()
      .filter((b) => player.ages.has(b.key))
      .map((b) => windowOf(b.type))
      .find(Boolean) ?? null
  /** The windows where something is being done right now. */
  const busy = new Set<WindowId>()
  for (const lane of Object.values(lanes)) {
    const win = lane.busy ? windowOf(lane.beat.type) : null
    if (win) busy.add(win)
  }

  // Proposals as they landed; once the run is over, any the stream reported without a step too.
  const proposals = useMemo(() => {
    const landed = view.proposalIds.map((pid) => feed.proposals.find((p) => p.id === pid)).filter((p): p is Proposal => Boolean(p))
    return ended ? [...landed, ...feed.proposals.filter((p) => !view.proposalIds.includes(p.id))] : landed
  }, [view.proposalIds, feed.proposals, ended])
  const [picked, setPicked] = useState<number | null | undefined>(undefined)
  const openId = picked !== undefined ? picked : ended ? (proposals[0]?.id ?? null) : (view.freshProposal ?? proposals[proposals.length - 1]?.id ?? null)

  // The practice bank: the action running now, or the one the window still shows.
  const running = feed.actions.find((a) => a.status === 'running') ?? null
  const runningId = running?.id ?? null
  const [bankFor, setBankFor] = useState<number | null>(null)
  const [flash, setFlash] = useState<{ id: number; status: 'done' | 'failed' | 'undone' } | null>(null)
  const flashTimer = useRef(0)
  const wasRunning = useRef<number | null>(null)
  const actions = feed.actions
  useEffect(() => {
    if (runningId !== null) {
      wasRunning.current = runningId
      setBankFor(runningId)
      setFlash(null)
      return
    }
    const finished = actions.find((a) => a.id === wasRunning.current)
    wasRunning.current = null
    if (!finished || finished.status === 'running') return
    window.clearTimeout(flashTimer.current)
    setFlash({ id: finished.id, status: finished.status })
    flashTimer.current = window.setTimeout(() => setFlash(null), 7000)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runningId])
  useEffect(() => () => window.clearTimeout(flashTimer.current), [])
  // The scout needs its browser back when the run goes on to read another page.
  const web = lanes.web ?? null
  const webKey = web?.beat.key
  useEffect(() => {
    if (runningId === null && webKey) setBankFor(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webKey])
  const closeBank = () => {
    window.clearTimeout(flashTimer.current)
    setBankFor(null)
    setFlash(null)
  }
  const bankAction = actions.find((a) => a.id === bankFor) ?? null
  const bankOpen = bankAction !== null
  const acting = running !== null
  const accounts = feed.accounts ?? workspace.data?.accounts ?? []

  const active: WindowId | null = acting ? 'bank' : ended ? (flash && bankOpen ? 'bank' : null) : (beat && windowOf(beat.type)) || lastWindow

  const [undoUntil, setUndoUntil] = useState<Record<number, string | null>>({})
  const onApprove = async (proposal: Proposal) => {
    const result = local ? fixture.approve(proposal.id) : await moneyApi.approve(id, proposal.id, lang)
    setUndoUntil((all) => ({ ...all, [result.action.id]: result.action.undo_until }))
    setPicked(proposal.id)
    return result
  }
  const onDecline = async (proposal: Proposal) => {
    if (local) fixture.decline(proposal.id)
    else await moneyApi.decline(id, proposal.id, lang)
  }
  const onUndo = async (actionId: number) => {
    if (local) fixture.undo(actionId)
    else await moneyApi.undo(id, actionId, lang)
    window.clearTimeout(flashTimer.current)
    setBankFor(actionId)
    setFlash({ id: actionId, status: 'undone' })
    flashTimer.current = window.setTimeout(() => setFlash(null), 6000)
  }

  const [answers, setAnswers] = useState<Record<string, string>>({})
  const onAnswer = (questionId: string | number, optionId: string) => {
    setAnswers((all) => ({ ...all, [String(questionId)]: optionId }))
    const question = view.questions.find((item) => String(item.id) === String(questionId))
    if (local || !question) return
    // The answer goes into the ledger for every payment from this payer; a review still
    // running counts from it, and a proposal it makes untrue is withdrawn.
    moneyApi
      .patchTransaction(id, question.txnId, { category: optionId, same_payer: true }, lang)
      .then(() => workspace.refetch())
      .catch(() => setAnswers((all) => Object.fromEntries(Object.entries(all).filter(([key]) => key !== String(questionId)))))
  }

  const names = useMemo(() => {
    const list = local ? fixture.categories : (workspace.data?.categories ?? [])
    return new Map(list.map((c) => [c.id, c.name]))
  }, [local, fixture.categories, workspace.data?.categories])
  const category = (key: string) => names.get(key) ?? (i18n.exists(`money.cat.${key}`) ? t(`money.cat.${key}`) : key)

  // ---------------------------------------------------------------- what Centrix says, and how it looks

  const flashed = flash ? (actions.find((a) => a.id === flash.id) ?? null) : null
  const talking = !ended || acting || flashed !== null
  const say = ((): string => {
    if (running) return running.steps[Math.min(running.at + 1, running.steps.length - 1)] ?? t('money.say.actionStart')
    if (flash && flashed) {
      if (flash.status === 'undone') return t('money.say.actionUndone')
      if (flash.status === 'failed') return t('money.say.actionFailed')
      return t('money.say.actionDone', { title: flashed.receipt?.title ?? flashed.title })
    }
    if (ended) return feed.status === 'done' ? t('money.end.title') : t('money.end.stopped')
    if (!beat) return t('money.say.start')
    if (player.waiting) return feed.step === 'research' || feed.step === 'propose' ? t(`money.say.waiting.${feed.step}`) : t('money.say.waiting')
    const act = beat.act
    switch (act.kind) {
      case 'scan':
        return view.linesRead >= act.total
          ? t('money.say.scanDone', { total: number(act.total) })
          : t('money.say.scan.voice')
      case 'classify':
        // One steady line while it sorts; the statement window counts.
        return t('money.say.classify.voice')
      case 'recurring':
        return t('money.say.recurring', { n: act.series.length })
      case 'search':
        // A query typed in another language stays in the browser window, out of the sentence.
        return fits(act.query, lang) ? t('money.say.search', { q: act.query }) : t('money.say.search.plain')
      case 'read':
        return t('money.say.read', { site: act.domain })
      case 'offer': {
        const offer = act.offer
        const key = offer.source !== 'web' ? 'money.say.offerFile' : offer.flexible ? 'money.say.offerFlexible' : 'money.say.offer'
        // A product named in another language is called by its bank and rate.
        const named = key === 'money.say.offerFlexible' || fits(offer.name, lang)
        return t(named ? key : `${key}.plain`, { bank: offer.bank, name: offer.name, rate: rate(offer.rate) })
      }
      case 'propose':
        return t('money.say.propose', { title: fix(feed.proposals.find((p) => p.id === act.proposal_id)?.title ?? act.text) })
      default:
        return act.kind === 'note' && !fits(act.text, lang) ? t('money.say.note.plain') : fix(act.text)
    }
  })()
  const mood: CentrixMood = running
    ? 'write'
    : flash
      ? flash.status === 'done'
        ? 'celebrate'
        : 'idle'
      : ended
        ? feed.status === 'done'
          ? 'celebrate'
          : 'sleep'
        : !beat
          ? 'idle'
          : player.waiting
            ? 'think'
            : MOOD[beat.type]

  const loading = !local && workspace.isPending
  const failedLoad = !local && workspace.isError && live.runId === null
  const idle = !local && workspace.isSuccess && known === null && target === null && live.runId === null
  // Centrix says what its bubble shows; a finished run opens on its end without a greeting.
  const silent = loading || idle || failedLoad || !talking || (openAtEnd && beats.length === 0) || player.opening
  const moodNow = useRef(mood)
  moodNow.current = mood
  // A line that counts (lines read, share sorted) is said once, without its changing figure.
  // The research is one calm sentence aloud, however many pages and rates pass on screen; a
  // pause for thought is silent; and nothing in another language's script is read out.
  const spoken = ((): string => {
    if (running || flash || ended || !beat) return say
    if (player.waiting) return ''
    if (type === 'scan' || type === 'classify') return t(`money.say.${type}.voice`)
    if (type === 'search' || type === 'read' || type === 'offer' || type === 'invest' || (type === 'note' && beat.step === 'research')) return t('money.say.research.voice')
    return say
  })()
  const speakable = spoken !== '' && fits(spoken, lang)
  // The beat this sentence is about stays on screen while it is said.
  if (said.text !== spoken) setSaid({ text: spoken, key: beat?.key ?? null })
  useEffect(() => {
    if (!voice.available || !voice.on || silent || !speakable) return
    speak(spoken, lang, moodNow.current)
  }, [spoken, speakable, lang, voice.available, voice.on, silent])
  useEffect(() => () => stopVoice(), [])

  // ---------------------------------------------------------------- positions on the canvas

  const canvas = useRef<HTMLDivElement>(null)
  const [spots, setSpots] = useState<Record<string, Box>>({})
  // A rate flies from the page to the table only where both are in sight (not on a phone).
  const webType = web?.beat.type
  const webAge = web?.age ?? 0
  const flying = wide && !still && web?.beat.act.kind === 'offer' && web.beat.act.offer.source === 'web'
  const landed = !flying || webAge >= FLY_LANDS
  const opened = webType !== 'read' || still || webAge >= PAGE_OPENS
  const measureKey = [player.started, [...player.latest].join(','), landed, opened, wide, bankOpen, view.rows.length, view.freshRow, view.investments.length, ended, runningId, running?.at, flash?.id, openId, proposals.length].join(':')
  useLayoutEffect(() => {
    const root = canvas.current
    if (!root || !wide) return
    const measure = () => {
      const base = root.getBoundingClientRect()
      const out: Record<string, Box> = { canvas: { x: 0, y: 0, w: base.width, h: base.height } }
      const add = (name: string, selector: string) => {
        const el = root.querySelector(selector)
        if (!el) return
        const r = el.getBoundingClientRect()
        if (r.width || r.height) out[name] = { x: r.left - base.left, y: r.top - base.top, w: r.width, h: r.height }
      }
      for (const w of TABS) add(w, `[data-window="${w}"]`)
      for (const [name, selector] of ANCHORS) add(name, selector)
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

  const at = (name: string, fx: number, fy: number): Point | null => {
    const box = spots[name]
    return box ? { x: box.x + box.w * fx, y: box.y + box.h * fy } : null
  }
  /** A point on something inside a window, kept inside that window (lists scroll). */
  const inside = (name: string, win: WindowId, fx: number, fy: number): Point | null => {
    const p = at(name, fx, fy)
    const box = spots[win]
    if (!p || !box) return null
    return { x: Math.min(Math.max(p.x, box.x + 12), box.x + box.w - 12), y: Math.min(Math.max(p.y, box.y + 44), box.y + box.h - 16) }
  }
  // A cursor's label hangs to its right: keep it on the canvas.
  const fit = (p: Point | null | false | undefined): Point | null =>
    p ? { x: Math.min(p.x, (spots.canvas?.w ?? 9999) - 150), y: Math.min(p.y, (spots.canvas?.h ?? 9999) - 34) } : null

  const calcSeen = view.calcs.length > 0 || view.taxes.length > 0
  const onStatement = lanes.statement?.busy ?? false
  const counting = lanes.calc?.busy ?? false
  const proposing = lanes.propose?.busy === true && lanes.propose.beat.type === 'propose'
  const analystBusy = acting || (flash !== null && bankOpen) || onStatement || counting || proposing
  const proposalBox = spots.proposal
  const analyst: Point | null = fit(
    (acting && (inside('step', 'bank', 0.74, 0.75) ?? at('bank', 0.5, 0.55))) ||
      (flash !== null && bankOpen && (inside('receipt', 'bank', 0.34, spots.receipt ? 54 / Math.max(spots.receipt.h, 1) : 0.4) ?? at('bank', 0.5, 0.6))) ||
      (proposing && proposalBox && inside('proposal', 'proposals', 0.42, Math.min(0.5, 8 / Math.max(proposalBox.h, 1)))) ||
      (counting && (inside('calc', 'figures', 0.88, 0.82) ?? at('figures', 0.3, 0.3))) ||
      (onStatement && (inside('row', 'statement', 0.56, 0.4) ?? at('statement', 0.6, 0.2))) ||
      // At rest: on the title bar of the window it last worked in.
      at(proposals.length ? 'proposals' : calcSeen ? 'figures' : 'statement', proposals.length ? 0.6 : calcSeen ? 0.26 : 0.3, proposals.length ? 0.03 : calcSeen ? 0.035 : 0.02),
  )
  const scoutBusy = !acting && (web?.busy ?? false)
  const scout: Point | null = fit(
    (scoutBusy && webType === 'search' && at('search', 0.78, 0.62)) ||
      (scoutBusy && webType === 'read' && (opened ? at('browser', 0.46, 0.56) : at('url', 0.35, 0.5))) ||
      (scoutBusy && webType === 'offer' && (landed ? (at('next', 0.5, -0.1) ?? at('offers', 0.5, 0.4)) : (at('figure', 0.85, 0.85) ?? at('browser', 0.46, 0.5)))) ||
      (scoutBusy && webType === 'invest' && (inside('invest', 'offers', 0.3, 0.6) ?? at('offers', 0.4, 0.75))) ||
      at('browser', 0.6, 0.2),
  )
  const taxBusy = !acting && (lanes.tax?.busy ?? false)
  // Its resting place stays clear of Centrix's bubble, which opens over the top of this window during research.
  const tax: Point | null = fit(
    (taxBusy && (inside('tax', 'figures', 0.9, 0.88) ?? at('figures', 0.75, 0.4))) ||
      at('figures', 0.6, !acting && !ended && (active === 'browser' || active === 'offers') ? 0.6 : 0.035),
  )

  // Centrix stands beside the window it works in, over a part of the desk that is quiet just then.
  const centrixAt: (Point & { flip?: boolean }) | null = (() => {
    const { statement, browser, offers, figures, proposals: desk, bank } = spots
    if (!statement || !browser || !offers || !figures || !desk) return null
    // In the bank: under its corner, so the steps and the receipt stay in full view.
    if ((acting || flash) && bankOpen && bank) return { x: bank.x + bank.w - 8, y: bank.y + bank.h - 14, flip: true }
    const w = active ?? 'statement'
    // Research and counting: over the proposals window, which is still empty then (the first
    // figures are already on the desk when the research starts).
    if (w === 'browser' || w === 'offers' || w === 'figures') return { x: desk.x + 12, y: desk.y + 48 }
    // Proposing: at the corner of the page it has finished with, the bubble opening over it.
    if (w === 'proposals') return { x: browser.x + browser.w - 8, y: browser.y + browser.h - 92, flip: true }
    return { x: statement.x + statement.w + 4, y: figures.y + figures.h - 100 }
  })()
  const flyFrom = at('figure', 0.5, 0.5) ?? at('browser', 0.46, 0.5)
  const flyTo = at('next', 0.5, 0.2)

  // ---------------------------------------------------------------- phone tabs

  const [pinned, setPinned] = useState<WindowId | null>(null)
  const tabList = TABS.filter((w) => w !== 'bank' || actions.length > 0)
  const phoneWindow: WindowId = pinned ?? active ?? (ended ? 'proposals' : (lastWindow ?? 'statement'))
  const tabs = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const row = tabs.current
    const tab = row?.querySelector<HTMLElement>(`[data-tab="${phoneWindow}"]`)
    if (tab && row) row.scrollTo({ left: tab.offsetLeft - row.clientWidth / 2 + tab.clientWidth / 2, behavior: 'smooth' })
  }, [phoneWindow])

  // ---------------------------------------------------------------- render

  // The steps in the top bar: one is under way while a beat of its kind works (several can be,
  // side by side); it is done once its beats are shown and a later step has begun.
  const stepOf = (kind: Beat['type']): Step | null =>
    kind === 'scan' ? 'read' : kind === 'classify' || kind === 'recurring' || kind === 'ask' ? 'sort' : kind === 'search' || kind === 'read' || kind === 'offer' || kind === 'invest' ? 'research' : kind === 'calc' || kind === 'tax' ? 'calc' : kind === 'propose' ? 'propose' : null
  const stepsNow = new Set<Step>()
  if (!ended) {
    for (const lane of Object.values(lanes)) {
      const step = lane.busy ? stepOf(lane.beat.type) : null
      if (step) stepsNow.add(step)
    }
    const leading = beat ? stepOf(beat.type) : null
    if (leading && !stepsNow.size) stepsNow.add(leading)
  }
  // Done: the run has moved past it, and all of its work has been shown.
  const serverAt = STEP_ORDER.indexOf(feed.step as Step)
  const pending = new Set<Step>()
  let reached = -1
  for (const b of beats) {
    const step = stepOf(b.type)
    if (!step) continue
    if (player.ages.has(b.key)) reached = Math.max(reached, STEP_ORDER.indexOf(step))
    else pending.add(step)
  }
  const stepsDone = new Set<Step>(STEP_ORDER.filter((step, index) => !stepsNow.has(step) && !pending.has(step) && index < serverAt && index <= reached))
  const stepAt: Step | null = ended ? null : (beat && stepOf(beat.type)) || (reached >= 0 ? STEP_ORDER[reached] : null)
  const stepIndex = stepAt ? STEP_ORDER.indexOf(stepAt) : -1
  const finished = ended && feed.status === 'done'
  const monthly = proposals.reduce((sum, p) => sum + p.impact_monthly, 0)
  const yearly = proposals.reduce((sum, p) => sum + p.impact_yearly, 0)
  const unit = money(0, lang).replace(/^0\s?/, '')

  const windows: Record<WindowId, (cls: string) => React.ReactNode> = {
    statement: (cls) => <StatementWindow state={view} active={active === 'statement' || busy.has('statement')} category={category} unit={unit} answers={answers} onAnswer={onAnswer} className={cls} />,
    browser: (cls) => <BrowserWindow beat={view.browser} inBeat={view.browserFor} active={active === 'browser' || busy.has('browser') || ((active === 'offers' || busy.has('offers')) && !landed)} waiting={player.waiting} className={cls} />,
    offers: (cls) => <OffersWindow offers={view.offers} freshKey={view.freshOffer} investments={view.investments} freshInvest={view.freshInvest} active={(active === 'offers' || busy.has('offers')) && landed} className={cls} />,
    figures: (cls) => <FiguresWindow calcs={view.calcs} taxes={view.taxes} freshCalc={view.freshCalc} freshTax={view.freshTax} lang={lang} active={active === 'figures' || busy.has('figures')} className={cls} />,
    proposals: (cls) => (
      <ProposalsWindow
        proposals={proposals}
        actions={actions}
        offers={view.offers}
        undoUntil={undoUntil}
        openId={openId}
        freshId={ended ? null : view.freshProposal}
        lang={lang}
        active={active === 'proposals'}
        natural={!wide}
        onOpen={setPicked}
        onApprove={onApprove}
        onDecline={onDecline}
        onUndo={onUndo}
        className={cls}
      />
    ),
    bank: (cls) => (
      <BankWindow accounts={accounts} action={bankAction ?? actions[actions.length - 1] ?? null} lang={lang} active={active === 'bank'} onClose={wide ? closeBank : undefined} className={cls} />
    ),
  }

  const endCard = ended && !idle && beats.length > 0 && (
    <EndCard
      id={id}
      done={feed.status === 'done'}
      proposals={proposals.length}
      monthly={monthly}
      yearly={yearly}
      lang={lang}
      quiet={talking}
      onRetry={local ? undefined : () => start.mutate()}
    />
  )

  // A replayed review says so on every size of screen.
  const footnote = feed.replay ? `${t('money.replay')} · ${t('money.disclaimer')}` : t('money.disclaimer')

  return (
    <div className="flex min-h-dvh flex-col bg-frost text-ink lg:h-dvh lg:overflow-hidden">
      <h1 className="sr-only">{t('money.heading')}</h1>
      <header className="relative z-30 flex h-14 shrink-0 items-center gap-2 border-b border-line bg-white/90 px-3 backdrop-blur sm:gap-3 sm:px-5 xl:gap-5">
        <Link to="/" className="shrink-0 rounded-lg" aria-label="Centrix">
          <Logo className="hidden sm:inline-flex" />
          <Mark className="sm:hidden" />
        </Link>
        <StepTrack now={stepsNow} done={stepsDone} finished={finished} className="hidden md:flex" />
        {stepIndex >= 0 && (
          <span className="num min-w-0 truncate rounded-full bg-violet-wash px-2.5 py-1 text-[0.72rem] font-semibold whitespace-nowrap text-violet-ink md:hidden">
            {t('money.stat.step', { n: stepIndex + 1, total: STEP_ORDER.length, name: t(`money.step.${stepAt}`) })}
          </span>
        )}
        {feed.replay && (
          <span title={t('money.replay.title')} className="hidden shrink-0 items-center gap-1.5 rounded-full bg-cloud py-1 pr-1 pl-2.5 text-[0.72rem] text-quiet ring-1 ring-line lg:inline-flex">
            <History className="size-3" aria-hidden="true" />
            <span className="hidden min-[1400px]:inline 2xl:hidden">{t('money.replay.short')}</span>
            <span className="hidden 2xl:inline">{t('money.replay')}</span>
            <button
              type="button"
              disabled={start.isPending}
              onClick={() => start.mutate(false)}
              className="rounded-full bg-white px-2 py-0.5 font-semibold text-ink ring-1 ring-line hover:ring-ink/40 disabled:opacity-60"
            >
              {t('money.replay.live')}
            </button>
          </span>
        )}
        <div className="ml-auto flex shrink-0 items-center gap-2 sm:gap-3 xl:gap-4">
          <dl className="flex items-center gap-3 text-[0.75rem] xl:gap-4">
            <Stat icon={<Clock className="size-3.5" aria-hidden="true" />} name={t('money.stat.elapsed')} value={elapsedClock(feed.seconds !== null && ended && openAtEnd ? feed.seconds * 1000 : player.elapsed)} className="hidden min-[26rem]:flex" />
            <Stat icon={<Rows3 className="size-3.5" aria-hidden="true" />} name={t('money.stat.lines')} label={t('money.stat.lines.short')} value={number(view.linesRead)} className="hidden sm:flex" />
            <Stat icon={<ListChecks className="size-3.5" aria-hidden="true" />} name={t('money.stat.sorted')} label={t('money.stat.sorted')} value={percent(view.sortedShare)} className="hidden sm:flex" />
            <Stat icon={<Globe className="size-3.5" aria-hidden="true" />} name={t('money.stat.sources')} label={t('money.stat.sources.short')} value={number(view.sources)} className="hidden sm:flex" />
            <Stat icon={<Lightbulb className="size-3.5" aria-hidden="true" />} name={t('money.stat.proposals')} label={t('money.stat.proposals')} value={number(proposals.length)} />
          </dl>
          {voice.available && (
            <button
              type="button"
              onClick={voice.toggle}
              aria-pressed={voice.on}
              aria-label={t('run.voice')}
              title={t(voice.on ? 'run.voice.mute' : 'run.voice.unmute')}
              className={cn('grid size-8 shrink-0 place-items-center rounded-full border border-line bg-white hover:text-ink', voice.on ? 'text-ink' : 'text-quiet')}
            >
              {voice.on ? <Volume2 className={cn('size-4', voice.speaking && 'text-violet')} aria-hidden="true" /> : <VolumeX className="size-4" aria-hidden="true" />}
            </button>
          )}
          <LangSwitch />
          {!ended && (
            <button
              type="button"
              onClick={() => skip.mutate()}
              disabled={skip.isPending}
              className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-ink px-2.5 text-[0.8rem] sm:px-3 font-semibold whitespace-nowrap text-white transition-colors hover:bg-ink-soft disabled:opacity-70"
            >
              <SkipForward className={cn('size-3.5', skip.isPending && 'animate-pulse')} aria-hidden="true" />
              <span className="sr-only sm:not-sr-only">{t(skip.isPending ? 'money.skip.busy' : 'money.skip.run')}</span>
            </button>
          )}
        </div>
      </header>

      {wide ? (
        <main ref={canvas} className="dotgrid relative min-h-0 flex-1 p-4">
          {/* Twelve columns, two rows: the statement tall on the left; the browser over tax & figures; the offers over the proposals. */}
          <div className="grid h-full grid-cols-12 gap-4">
            <div className="col-span-3 flex min-h-0 min-w-0 flex-col gap-4">
              {windows.statement('flex-1')}
              <AnimatePresence>{endCard}</AnimatePresence>
            </div>
            <div className="col-span-4 flex min-h-0 min-w-0 flex-col gap-4">
              <div className="relative min-h-0 flex-[0.7]">
                <div className="h-full" aria-hidden={bankOpen || undefined}>
                  {windows.browser('h-full')}
                </div>
                <AnimatePresence>
                  {bankOpen && (
                    <motion.div
                      key="bank"
                      className="absolute inset-0 z-10"
                      initial={still ? false : { opacity: 0, y: 36, scale: 0.97 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={still ? { opacity: 0 } : { opacity: 0, y: 24, scale: 0.98 }}
                      transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                    >
                      {windows.bank('h-full')}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
              {windows.figures('flex-1')}
            </div>
            <div className="col-span-5 flex min-h-0 min-w-0 flex-col gap-4">
              {windows.offers('flex-[0.6]')}
              {windows.proposals('flex-1')}
            </div>
          </div>

          {/* The rate flies from the page into the offers table. */}
          <AnimatePresence>
            {flying && flyFrom && flyTo && webAge > FLY_FROM && webAge < FLY_LANDS + 100 && web?.beat.act.kind === 'offer' && (
              <motion.div
                key={web.beat.key}
                className="num pointer-events-none absolute top-0 left-0 z-30 rounded-lg bg-violet px-2.5 py-1 text-[0.85rem] font-semibold text-white shadow-lift"
                initial={{ x: flyFrom.x - 24, y: flyFrom.y - 14, scale: 1, opacity: 1 }}
                animate={{ x: flyTo.x - 24, y: flyTo.y - 14, scale: 0.9, opacity: 0.95 }}
                exit={{ opacity: 0, transition: { duration: 0.12 } }}
                transition={{ duration: (FLY_LANDS - FLY_FROM) / 1000, ease: [0.4, 0, 0.2, 1] }}
              >
                {rate(web.beat.act.offer.rate)}
              </motion.div>
            )}
          </AnimatePresence>

          {/* The three cursors. */}
          {!idle && !loading && (!ended || acting || flash) && (
            <div className="pointer-events-none absolute inset-0 z-20">
              {scout && !ended && !bankOpen && <AgentCursor role="scout" label={t('money.cursor.scout')} x={scout.x} y={scout.y} className={cn(!scoutBusy && 'opacity-60')} />}
              {tax && !ended && <AgentCursor role="tax" label={t('money.cursor.tax')} x={tax.x} y={tax.y} className={cn(!taxBusy && 'opacity-60')} />}
              {analyst && <AgentCursor role="analyst" label={t('money.cursor.analyst')} x={analyst.x} y={analyst.y} className={cn(!analystBusy && 'opacity-60')} />}
            </div>
          )}

          {/* Centrix and what it says. */}
          {!idle && !loading && talking && centrixAt && (
            <div
              className="pointer-events-none absolute top-0 left-0 z-20 transition-transform duration-[1100ms] ease-[cubic-bezier(0.22,1,0.36,1)]"
              style={{ transform: `translate(${centrixAt.x}px, ${centrixAt.y}px)` }}
            >
              <div className={cn('flex items-end gap-2', centrixAt.flip && '-translate-x-full flex-row-reverse')}>
                <VoicedCentrix mood={mood} size={76} label="Centrix" />
                <AnimatePresence mode="wait">
                  <motion.div
                    key={say}
                    initial={still ? false : { opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.22 }}
                    className="mb-9 w-max max-w-[19rem]"
                  >
                    <CentrixSays tail={centrixAt.flip ? 'right' : 'left'} className="text-[0.84rem] ring-1 ring-line/70">
                      {say}
                    </CentrixSays>
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>
          )}
          <p className="pointer-events-none absolute right-5 bottom-0.5 text-[0.64rem] text-quiet/90">{footnote}</p>
        </main>
      ) : (
        <main ref={canvas} className="dotgrid flex min-w-0 flex-1 flex-col gap-3 px-3 pt-3 pb-[calc(4.75rem+env(safe-area-inset-bottom))]">
          {pinned && (
            <button type="button" onClick={() => setPinned(null)} className="self-start rounded-full bg-violet-wash px-3 py-1.5 text-[0.78rem] font-semibold text-violet-ink">
              {t('run.follow')}
            </button>
          )}
          {!idle && !loading && talking && (
            <div className="flex items-center gap-2">
              <VoicedCentrix mood={mood} size={52} label="Centrix" className="shrink-0" />
              <CentrixSays tail="left" className="min-w-0 text-[0.85rem]">
                {say}
              </CentrixSays>
            </div>
          )}
          {endCard}
          <div className={cn('flex min-w-0 flex-col', phoneWindow === 'proposals' ? 'min-h-[40svh]' : 'h-[calc(100svh-17rem)] min-h-[340px]')}>
            {windows[phoneWindow](phoneWindow === 'proposals' ? 'min-h-[40svh]' : 'h-full')}
          </div>
          <p className="text-[0.66rem] text-quiet">{footnote}</p>
          <nav
            ref={tabs}
            aria-label={t('money.win.tabs')}
            className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md"
          >
            <ul className="mx-auto flex max-w-[32rem]">
              {tabList.map((w) => {
                const Icon = TAB_ICONS[w]
                const on = phoneWindow === w
                return (
                  <li key={w} className="min-w-0 flex-1">
                    <button
                      type="button"
                      data-tab={w}
                      onClick={() => setPinned(pinned === w ? null : w)}
                      aria-pressed={on}
                      className={cn('flex h-[3.75rem] w-full flex-col items-center justify-center gap-0.5 px-0.5', on ? 'text-brand-ink' : 'text-quiet')}
                    >
                      <span className={cn('relative grid h-7 w-11 place-items-center rounded-full transition-colors', on && 'bg-brand-wash')}>
                        <Icon className="size-[1.25rem]" strokeWidth={on ? 2 : 1.75} aria-hidden="true" />
                        {/* Where Centrix is working now, when another window is in sight. */}
                        {active === w && !on && <span className="absolute top-0 right-1 size-2 rounded-full bg-violet ring-2 ring-white" />}
                        {w === 'proposals' && proposals.length > 0 && (
                          <span className="figure absolute -top-1 -right-0.5 grid min-w-[1.05rem] place-items-center rounded-full bg-brand px-1 text-[0.64rem] leading-[1.05rem] font-semibold text-on-brand">
                            {proposals.length}
                          </span>
                        )}
                      </span>
                      <span className={cn('max-w-full truncate text-[0.66rem] leading-[1.25]', on ? 'font-semibold' : 'font-medium')}>{t(`money.tab.${w}`)}</span>
                    </button>
                  </li>
                )
              })}
            </ul>
          </nav>
        </main>
      )}

      {/* Nothing has run yet, or the workspace did not load. */}
      {(idle || failedLoad) && (
        <div className="fixed inset-0 z-40 grid place-items-center bg-frost/55 p-4 backdrop-blur-[3px]">
          <motion.div
            role="dialog"
            aria-modal="false"
            initial={still ? false : { opacity: 0, y: 24, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
            className="w-full max-w-[32rem] rounded-[22px] border border-line bg-white p-7 text-center shadow-panel"
          >
            <Centrix mood={idle ? 'idle' : 'sleep'} size={92} label="Centrix" className="mx-auto" />
            {idle ? (
              <>
                <h2 className="mt-4 text-[1.5rem] font-semibold">{t('money.idle.title')}</h2>
                <p className="mt-2 text-quiet">{t('money.idle.lead')}</p>
                <button
                  type="button"
                  onClick={() => start.mutate()}
                  disabled={start.isPending}
                  className="mt-6 inline-flex items-center gap-2 rounded-full bg-brand px-6 py-3 font-semibold text-on-brand shadow-cta hover:bg-brand-hover disabled:opacity-60"
                >
                  {t('money.idle.start')}
                  <ArrowRight className="size-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => skip.mutate()}
                  disabled={skip.isPending || start.isPending}
                  className="mt-3 flex w-full items-center justify-center gap-1.5 text-[0.9rem] font-medium text-quiet hover:text-ink disabled:opacity-60"
                >
                  <SkipForward className={cn('size-4', skip.isPending && 'animate-pulse')} aria-hidden="true" />
                  {t(skip.isPending ? 'money.skip.busy' : 'money.skip.idle')}
                </button>
              </>
            ) : (
              <>
                <p className="mt-4 text-quiet">{t('common.loadFailed')}</p>
                <button
                  type="button"
                  onClick={() => void workspace.refetch()}
                  className="mt-5 inline-flex items-center gap-2 rounded-full bg-ink px-5 py-2.5 font-medium text-white"
                >
                  <RotateCcw className="size-4" aria-hidden="true" />
                  {t('common.retry')}
                </button>
              </>
            )}
          </motion.div>
        </div>
      )}
    </div>
  )
}

function Stat({ icon, name, label, value, className }: { icon: React.ReactNode; name: string; label?: string; value: string; className?: string }) {
  return (
    <div className={cn('flex items-center gap-1.5 whitespace-nowrap', className)} title={name}>
      <span className="text-quiet">{icon}</span>
      <dt className={label ? 'hidden text-quiet min-[1600px]:block' : 'sr-only'}>
        <span aria-hidden="true">{label}</span>
        <span className="sr-only">{name}</span>
      </dt>
      <dd className="num font-semibold text-ink">{value}</dd>
    </div>
  )
}

/** The calm end of the review: how many proposals, what they add up to, and the way on. */
function EndCard({
  id,
  done,
  proposals,
  monthly,
  yearly,
  lang,
  quiet,
  onRetry,
}: {
  id: string
  done: boolean
  proposals: number
  monthly: number
  yearly: number
  lang: Lang
  /** Centrix is speaking elsewhere on the desk: no second Centrix here. */
  quiet: boolean
  onRetry?: () => void
}) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  return (
    <motion.section
      data-anchor="end-card"
      aria-live="polite"
      initial={still ? false : { opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
      className="shrink-0 rounded-[16px] border border-line bg-white p-4 shadow-window"
    >
      <div className="flex items-center gap-3">
        {!quiet && <Centrix mood={done ? 'celebrate' : 'sleep'} size={52} label="Centrix" className="shrink-0" />}
        <h2 className="font-heading text-[1.02rem] leading-snug font-semibold text-ink">{t(done ? 'money.end.title' : 'money.end.stopped')}</h2>
      </div>
      {done && (
        <dl className="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 border-t border-line pt-3">
          <div>
            <dt className="text-[0.7rem] text-quiet">{t('money.end.proposals')}</dt>
            <dd className="figure mt-0.5 text-[1.5rem] leading-none font-semibold text-ink">{number(proposals)}</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-[0.7rem] text-quiet">{t('money.end.monthly')}</dt>
            <dd className="mt-0.5 flex flex-wrap items-baseline gap-x-1 whitespace-nowrap">
              <span className="figure text-[1.5rem] leading-none font-semibold text-brand-ink">+{number(monthly)}</span>
              <span className="text-[0.7rem] text-quiet">{money(0, lang).replace(/^0\s?/, '')}</span>
            </dd>
          </div>
          {yearly > 0 && (
            <div className="col-span-2 flex items-baseline justify-between gap-3 text-[0.76rem]">
              <dt className="text-quiet">{t('money.end.yearly')}</dt>
              <dd className="num font-semibold text-ink">+{money(yearly, lang)}</dd>
            </div>
          )}
        </dl>
      )}
      <div className="mt-3.5 flex flex-wrap items-center gap-2">
        <Link to={`/w/${id}`} className="inline-flex h-10 items-center gap-2 rounded-full bg-ink px-4.5 text-[0.88rem] font-medium whitespace-nowrap text-white hover:bg-ink-soft lg:max-xl:px-3.5 lg:max-xl:text-[0.8rem]">
          {t('money.end.open')}
          <ArrowRight className="size-4 lg:max-xl:hidden" aria-hidden="true" />
        </Link>
        {!done && onRetry && (
          <button type="button" onClick={onRetry} className="inline-flex h-10 items-center gap-1.5 rounded-full px-4 text-[0.88rem] font-medium text-quiet ring-1 ring-line hover:text-ink">
            <RotateCcw className="size-4" aria-hidden="true" />
            {t('money.end.retry')}
          </button>
        )}
      </div>
    </motion.section>
  )
}
