// The research screen's windows: the chrome every window shares, and the console, the findings
// board and the plan document. The map and the browser have their own files.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, CircleDashed, FileText, Loader2, Sparkles, SquareTerminal } from 'lucide-react'
import type { CalcFigure, StatFigure } from '@/lib/events'
import type { Lang } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { otherScript } from '@/lib/voice'
import { compactParts, count, number } from '@/lib/format'
import { cn } from '@/lib/utils'
import { type Act, type Beat, type Finding, host, STEP_ORDER, type WindowId } from './model'

export function Window({
  id,
  title,
  icon,
  status,
  active,
  dark = false,
  className,
  bodyClassName,
  children,
}: {
  id: WindowId
  title: string
  icon: ReactNode
  status?: ReactNode
  active: boolean
  dark?: boolean
  className?: string
  bodyClassName?: string
  children: ReactNode
}) {
  return (
    <section
      data-window={id}
      aria-label={title}
      className={cn(
        'relative flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[16px] border shadow-window transition-[box-shadow,border-color,transform] duration-500',
        dark ? 'border-ink-soft bg-ink text-white' : 'border-line bg-white text-ink',
        active && (dark ? 'ring-2 ring-violet/70' : 'border-violet/50 ring-4 ring-violet/12'),
        className,
      )}
    >
      <header
        className={cn(
          'flex h-9 shrink-0 items-center gap-2 border-b px-3 text-[0.78rem]',
          dark ? 'border-white/10 text-white/80' : 'border-line bg-cloud text-quiet',
        )}
      >
        <span className={cn('grid size-5 place-items-center', dark ? 'text-brand' : 'text-ink')}>{icon}</span>
        <span className={cn('font-semibold', dark ? 'text-white' : 'text-ink')}>{title}</span>
        {active && (
          <span className="relative ml-0.5 flex size-2">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-violet opacity-60" />
            <span className="relative inline-flex size-2 rounded-full bg-violet" />
          </span>
        )}
        <span className="ml-auto min-w-0 truncate">{status}</span>
      </header>
      <div className={cn('relative min-h-0 flex-1', bodyClassName)}>{children}</div>
    </section>
  )
}

// ---------------------------------------------------------------- console

const KIND_COLOUR: Record<string, string> = {
  search: 'text-brand',
  read: 'text-sky',
  calc: 'text-[#a08bff]',
  write: 'text-[#7cc0ff]',
  note: 'text-white/55',
  saved: 'text-profit',
}

function clock(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

export function ConsoleWindow({
  beats,
  shown,
  times,
  steps,
  step,
  waiting,
  waited = 0,
  titles = {},
  finished,
  active,
  className,
}: {
  beats: Beat[]
  shown: number
  /** When each beat appeared, ms from the start. */
  times: number[]
  steps: { id: string; label: string }[]
  step: string | null
  waiting: boolean
  /** ms Centrix has been thinking with nothing new to show. */
  waited?: number
  /** The plan's section titles in the screen's language, by section id. */
  titles?: Record<string, string>
  finished: boolean
  active: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const visible = beats.slice(0, shown)
  const lines = visible.slice(-40)
  const at = STEP_ORDER.indexOf(step ?? '')
  return (
    <Window
      id="console"
      dark
      title={t('run.win.console')}
      icon={<SquareTerminal className="size-4" aria-hidden="true" />}
      active={active}
      className={className}
      bodyClassName="flex flex-col"
    >
      <ol className="grid shrink-0 grid-cols-4 gap-1.5 border-b border-white/10 px-3 py-2.5">
        {STEP_ORDER.map((id, index) => {
          const done = finished || index < at
          const running = !finished && index === at
          const label = steps.find((s) => s.id === id)?.label ?? t(`run.step.${id}`)
          return (
            <li key={id} className="min-w-0" title={label}>
              <div className="flex items-center gap-1 text-[0.7rem] text-white/75">
                {done ? (
                  <Check className="size-3 text-profit" aria-hidden="true" />
                ) : running ? (
                  <Loader2 className="size-3 animate-spin text-violet" aria-hidden="true" />
                ) : (
                  <CircleDashed className="size-3 text-white/30" aria-hidden="true" />
                )}
                <span className="truncate">{t(`run.step.${id}`)}</span>
              </div>
              <div className="mt-1 h-1 overflow-hidden rounded-full bg-white/10">
                <div
                  className={cn('h-full rounded-full transition-[width] duration-700', done ? 'w-full bg-profit' : running ? 'w-2/3 bg-violet' : 'w-0')}
                />
              </div>
            </li>
          )
        })}
      </ol>
      <div className="mono flex min-h-0 flex-1 flex-col justify-end overflow-hidden px-3 py-2 text-[0.72rem] leading-[1.55]">
        {lines.map((beat, i) => {
          const index = visible.length - lines.length + i
          const kind = beat.type === 'saved' ? 'saved' : (beat.act?.kind ?? 'note')
          const text =
            beat.type === 'saved' ? (
              `✓ ${titles[beat.saved!.section] ?? beat.saved!.section} · ${t('run.plan.checked', { n: number(beat.saved!.checked) })}`
            ) : (
              <ConsoleText beat={beat} />
            )
          const last = index === visible.length - 1
          return (
            <div key={beat.key} className={cn('flex gap-2', !last && 'opacity-70')}>
              <span className="shrink-0 text-white/35">{clock(times[index] ?? 0)}</span>
              <span className={cn('w-12 shrink-0', KIND_COLOUR[kind])}>{t(`run.console.kind.${kind}`)}</span>
              <span className="min-w-0 break-words text-white/90">
                {text}
                {last && !finished && <span className="ml-0.5 inline-block h-3 w-1.5 translate-y-0.5 animate-caret bg-white/80" />}
              </span>
            </div>
          )
        })}
        {waiting && (
          <div className="mt-0.5 flex items-center gap-2 text-white/45">
            <Loader2 className="size-3 animate-spin" aria-hidden="true" />
            {t('run.console.thinking', { n: number(Math.floor(waited / 1000)) })}
          </div>
        )}
      </div>
    </Window>
  )
}

/** A console line. A search query and a page's title are somebody else's words, often in
 * another language than the screen: they are set apart as quotes. */
function ConsoleText({ beat }: { beat: Beat }) {
  const lang = useLang()
  const act = beat.act!
  const quote = beat.type === 'search' ? act.query : beat.type === 'page' ? act.title : undefined
  if (!quote) return <>{act.text}</>
  const at = act.text.indexOf(': ')
  const lead = at > -1 && at < 40 ? act.text.slice(0, at + 2) : ''
  const where = beat.type === 'search' ? (act.sites ?? []).join(', ') : (act.domain ?? host(act.url))
  // One language in a line: words in another alphabet are left to the browser window, which
  // shows the page as it is, and the line names the site instead.
  if (where && otherScript(quote, lang))
    return (
      <>
        {lead}
        <span className="text-white/60">{where}</span>
      </>
    )
  return (
    <>
      {lead}
      <span translate="no" className="text-white/60 italic">«{quote}»</span>
      {where && <span className="text-white/45"> · {where}</span>}
    </>
  )
}

// ---------------------------------------------------------------- findings

export function figureText(figure: CalcFigure, lang: Lang, t: (k: string, o?: Record<string, unknown>) => string) {
  if (figure.unit === 'per_day') return { value: count(figure.value), unit: t('run.unit.perDay') }
  if (figure.unit === 'people') return { value: number(figure.value), unit: t('run.unit.people') }
  if (figure.unit === 'places') return { value: number(figure.value), unit: '' }
  const { text, unit } = compactParts(figure.value, lang)
  return { value: text, unit }
}

export function statText(figure: StatFigure): { value: string; unit: string } {
  return { value: number(figure.value, figure.value < 1000 && !Number.isInteger(figure.value) ? 1 : 0), unit: figure.unit }
}

function FindingCard({ finding, lang, fresh }: { finding: Finding; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const tr = (k: string, o: Record<string, unknown> = {}) => String(t(k, o))
  let label = ''
  let value = ''
  let unit = ''
  let source = ''
  let tone = 'bg-cloud'
  if (finding.kind === 'site') {
    label = tr(`run.fig.${finding.figure.key}`)
    ;({ value, unit } = figureText(finding.figure, lang, tr))
    source = tr('run.find.maps')
    tone = 'bg-brand-wash'
  } else if (finding.kind === 'stat') {
    label = `${finding.figure.label}, ${finding.figure.period}`
    ;({ value, unit } = statText(finding.figure))
    source = 'stat.uz'
    tone = 'bg-sky-wash'
  } else if (finding.kind === 'fact') {
    const fact = finding.act.fact
    label = fact?.label ?? finding.act.text
    if (fact) {
      const money = !fact.unit || /so.?m|сум|uzs/i.test(fact.unit)
      if (money && fact.value >= 1000) ({ text: value, unit } = compactParts(fact.value, lang))
      else {
        value = number(fact.value, Number.isInteger(fact.value) ? 0 : 1)
        unit = fact.unit ?? ''
      }
    }
    source = fact?.domain ?? host(finding.act.url)
    tone = 'bg-violet-wash'
  } else {
    label = tr(`run.fig.${finding.figure.key}`)
    ;({ value, unit } = figureText(finding.figure, lang, tr))
    source = tr('run.find.calc')
  }
  return (
    <motion.li
      layout
      initial={{ opacity: 0, y: -10, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      className={cn('rounded-xl border border-line px-3 py-2', fresh ? 'bg-white ring-2 ring-violet/35' : 'bg-white')}
    >
      <p className="line-clamp-2 text-[0.72rem] leading-tight text-quiet">{label}</p>
      <p className="mt-1 flex items-baseline gap-1">
        <span className="figure text-[1.35rem] leading-none font-semibold text-ink">{value}</span>
        <span className="text-[0.72rem] text-quiet">{unit}</span>
      </p>
      <p className="mt-1.5 flex items-center gap-1 text-[0.66rem] text-quiet">
        <span className={cn('inline-block size-1.5 rounded-full', tone === 'bg-violet-wash' ? 'bg-violet' : tone === 'bg-sky-wash' ? 'bg-sky' : tone === 'bg-brand-wash' ? 'bg-brand' : 'bg-ink/40')} />
        <span className="truncate">{finding.kind === 'calc' || finding.kind === 'site' ? source : tr('run.find.from', { site: source })}</span>
      </p>
    </motion.li>
  )
}

export function FindingsWindow({
  items,
  lang,
  freshKey,
  active,
  className,
}: {
  items: Finding[]
  lang: Lang
  freshKey: string | null
  active: boolean
  className?: string
}) {
  const { t } = useTranslation()
  return (
    <Window
      id="findings"
      title={t('run.win.findings')}
      icon={<Sparkles className="size-4" aria-hidden="true" />}
      status={items.length ? <span className="num">{number(items.length)}</span> : null}
      active={active}
      className={className}
    >
      <div data-anchor="findings-top" className="absolute inset-x-3 top-3 h-12" />
      {items.length === 0 ? (
        <p className="grid h-full place-items-center px-6 text-center text-[0.82rem] text-quiet">{t('run.find.empty')}</p>
      ) : (
        <ul className="grid h-full auto-rows-min grid-cols-2 content-start gap-2 overflow-hidden p-3">
          <AnimatePresence initial={false}>
            {items.slice(0, 10).map((item) => (
              <FindingCard key={item.key} finding={item} lang={lang} fresh={item.key === freshKey} />
            ))}
          </AnimatePresence>
        </ul>
      )}
    </Window>
  )
}

// ---------------------------------------------------------------- plan

export interface PlanRow {
  id: string
  title: string
  state: 'pending' | 'writing' | 'saved'
  checked: number
  text: string | null
}

export function PlanWindow({
  doc,
  rows,
  active,
  className,
}: {
  doc: string
  rows: PlanRow[]
  active: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const done = rows.filter((r) => r.state === 'saved').length
  return (
    <Window
      id="plan"
      title={t('run.win.plan')}
      icon={<FileText className="size-4" aria-hidden="true" />}
      status={rows.length ? <span className="num">{`${done}/${rows.length}`}</span> : null}
      active={active}
      className={className}
      bodyClassName="bg-cloud"
    >
      <div className="absolute inset-0 overflow-hidden px-4 pt-3">
        <div className="rounded-t-lg border border-b-0 border-line bg-white px-4 pt-3 pb-6 shadow-card">
          <p className="truncate font-heading text-[0.86rem] font-semibold text-ink">{doc}</p>
          <ol className="mt-2 space-y-1.5">
            {rows.map((row, index) => (
              <li
                key={row.id}
                data-anchor={row.state === 'writing' ? 'plan-writing' : undefined}
                className={cn('rounded-md px-1.5 py-0.5 transition-colors', row.state === 'writing' && 'bg-sky-wash')}
              >
                <div className="flex items-center gap-2 text-[0.74rem]">
                  <span className="num w-4 shrink-0 text-right text-quiet">{index + 1}</span>
                  <span className={cn('min-w-0 flex-1 truncate', row.state === 'pending' ? 'text-quiet' : 'font-medium text-ink')}>
                    {row.title}
                  </span>
                  {row.state === 'saved' ? (
                    <motion.span
                      initial={still ? false : { scale: 0.4, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      className="inline-flex shrink-0 items-center gap-1 text-[0.66rem] text-profit"
                    >
                      <Check className="size-3" aria-hidden="true" />
                      {row.checked ? t('run.plan.checked', { n: number(row.checked) }) : t('run.plan.checkedNone')}
                    </motion.span>
                  ) : row.state === 'writing' ? (
                    <span className="shrink-0 text-[0.66rem] text-sky">{t('run.plan.writing')}</span>
                  ) : (
                    <span className="h-1 w-10 shrink-0 rounded-full bg-line" />
                  )}
                </div>
                {row.state !== 'pending' && row.text && (
                  <p className="mt-0.5 line-clamp-1 pl-6 text-[0.68rem] leading-snug text-quiet">{row.text}</p>
                )}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </Window>
  )
}

export type { Act }
