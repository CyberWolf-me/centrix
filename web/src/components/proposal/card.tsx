// The proposal card: one thing Centrix suggests, written as the chain the product is built on
// (Analysis, Understanding, Decision, Action). The chain is four small tabs with one sentence
// on screen at a time (the decision by default), what it rests on sits under Analysis, the one
// risk worth knowing under Decision, and below is the gesture that lets Centrix do it. After approval the same card shows the steps
// in the practice bank, then the receipt with a way back.
//
// It works on its own: give it `workspaceId` and it calls the server itself, or pass
// `onApprove` / `onDecline` / `onUndo` to do that elsewhere. The live state arrives as props
// (`proposal.status`, `action`), from the event stream or from the workspace view.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Fragment, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, ChevronDown, CircleSlash, Gauge, Globe, Loader2, ReceiptText, RotateCcw, ShieldCheck, ShieldOff, TriangleAlert, Undo2 } from 'lucide-react'
import type { Lang } from '@/lib/api'
import { moneyApi, type Proposal, type Receipt } from '@/lib/money'
import { clock, figureText, fullDate } from '@/lib/money-text'
import { MerchantLogo } from '@/components/brand/merchant'
import { brandIn } from '@/lib/brands'
import { money, number } from '@/lib/format'
import { cn } from '@/lib/utils'
import { HoldButton } from './hold-button'

/** An action as the card needs it: the event stream's shape and the workspace view's both fit. */
export interface CardAction {
  id: number
  steps: (string | { text: string; at?: string | null })[]
  /** The last step that is done (from `action.step`); without it the steps' own times say. */
  at?: number
  status: 'running' | 'done' | 'failed' | 'undone'
  receipt: Receipt | null
  undo_until?: string | null
}

/** An offer the evidence may point at, to name its page and date. */
export interface CardOffer {
  id: number
  url: string
  as_of: string
}

export interface ProposalCardProps {
  proposal: Proposal
  lang: Lang
  /** With it (and no callbacks) the card calls the server itself. */
  workspaceId?: string
  /** The action this proposal started, if any. */
  action?: CardAction | null
  /** Until when "Undo" works (ISO); overrides the action's own `undo_until`. */
  undoUntil?: string | null
  /** Offers the evidence can name by id. */
  offers?: CardOffer[]
  /** Collapsed to its heading when false. */
  open?: boolean
  /** Makes the heading a toggle. */
  onToggle?: () => void
  /** Just landed: a soft ring. */
  fresh?: boolean
  /** May answer with the action (for its `undo_until`). */
  onApprove?: (proposal: Proposal) => void | Promise<{ action?: { undo_until?: string | null } } | void>
  onDecline?: (proposal: Proposal) => void | Promise<unknown>
  onUndo?: (actionId: number, proposal: Proposal) => void | Promise<unknown>
  className?: string
}

const STEPS = ['analysis', 'understanding', 'decision', 'action'] as const
type Step = (typeof STEPS)[number]

function site(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

/** ms left until `until`, ticking each second; 0 when there is nothing to wait for. */
function useTimeLeft(until: string | null | undefined): number {
  const end = until ? Date.parse(until) : NaN
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (Number.isNaN(end)) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [end])
  return Number.isNaN(end) ? 0 : Math.max(0, end - now)
}

function stepText(step: string | { text: string }): string {
  return typeof step === 'string' ? step : step.text
}

function stepsDone(action: CardAction): number {
  if (action.status === 'done' || action.status === 'undone') return action.steps.length
  if (action.at !== undefined) return action.at + 1
  return action.steps.filter((s) => typeof s !== 'string' && s.at).length
}

export function ActionSteps({ action, className }: { action: CardAction; className?: string }) {
  const done = stepsDone(action)
  return (
    <ol className={cn('space-y-1.5', className)}>
      {action.steps.map((step, index) => {
        const ticked = index < done
        const running = action.status === 'running' && index === done
        return (
          <li
            key={index}
            data-anchor={running ? 'action-step' : undefined}
            className={cn('flex items-start gap-2 text-[0.8rem] leading-snug', ticked ? 'text-ink' : running ? 'text-ink' : 'text-quiet')}
          >
            <span className="mt-[1px] grid size-4 shrink-0 place-items-center">
              {ticked ? (
                <span className="grid size-4 place-items-center rounded-full bg-profit text-white">
                  <Check className="size-2.5" strokeWidth={3.5} aria-hidden="true" />
                </span>
              ) : running ? (
                <Loader2 className="size-3.5 animate-spin text-violet" aria-hidden="true" />
              ) : (
                <span className="size-1.5 rounded-full bg-line" />
              )}
            </span>
            <span className="min-w-0">{stepText(step)}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function ReceiptBlock({ receipt, className }: { receipt: Receipt; className?: string }) {
  const { t } = useTranslation()
  return (
    <div className={cn('rounded-xl border border-line bg-cloud px-3.5 py-3', className)}>
      <div className="flex items-center gap-2">
        <MerchantLogo name={receipt.title} size={18} fallback={<ReceiptText className="size-4 shrink-0 text-brand-strong" aria-hidden="true" />} />
        <p className="min-w-0 flex-1 truncate text-[0.84rem] font-semibold text-ink">{receipt.title}</p>
        <span className="sr-only">{t('money.card.receipt')}</span>
        <span className="mono shrink-0 text-[0.66rem] text-quiet">{receipt.reference}</span>
      </div>
      <dl className="mt-2 space-y-1 border-t border-dashed border-line pt-2">
        {receipt.lines.map((line) => (
          <div key={line.label} className="flex items-baseline justify-between gap-3 text-[0.76rem]">
            <dt className="min-w-0 text-quiet">{line.label}</dt>
            <dd className="num shrink-0 text-right font-medium text-ink">{typeof line.value === 'number' ? number(line.value) : line.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export function ProposalCard({
  proposal,
  lang,
  workspaceId,
  action = null,
  undoUntil,
  offers = [],
  open = true,
  onToggle,
  fresh = false,
  onApprove,
  onDecline,
  onUndo,
  className,
}: ProposalCardProps) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const [problem, setProblem] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [answered, setAnswered] = useState<string | null>(null)
  // One step of the chain shows at a time. A card that has just landed walks through the
  // first three by itself; a tap on a step takes over.
  const [picked, setPicked] = useState<Step | null>(null)
  const [walked, setWalked] = useState<Step>('analysis')
  useEffect(() => {
    if (!fresh || still || picked) return
    const timers = [window.setTimeout(() => setWalked('understanding'), 2400), window.setTimeout(() => setWalked('decision'), 4800)]
    return () => timers.forEach((timer) => window.clearTimeout(timer))
  }, [fresh, still, picked])
  const step: Step = picked ?? (fresh && !still ? walked : 'decision')
  const until = undoUntil ?? action?.undo_until ?? answered
  const left = useTimeLeft(proposal.status === 'done' ? until : null)

  const status = proposal.status
  const blocked = proposal.tier === 'never' && status === 'proposed'
  const neutral = proposal.impact_monthly === 0 && proposal.impact_yearly === 0
  // How a bank may score the person (our estimate), on a deposit or a loan.
  const scored = proposal.evidence.figures.find((figure) => figure.key === 'bank_score')
  // What it is worth: the proposal's own label, else its effect in money a month (or a year).
  const gain = proposal.impact_monthly !== 0 ? proposal.impact_monthly : proposal.impact_yearly
  const worth =
    proposal.impact_label ||
    (neutral ? '' : `${gain > 0 ? '+' : ''}${money(gain, lang)} ${t(proposal.impact_monthly !== 0 ? 'ws.impact.month' : 'ws.impact.year')}`)

  const approve = async () => {
    setProblem(false)
    setBusy(true)
    try {
      const result = onApprove ? await onApprove(proposal) : workspaceId ? await moneyApi.approve(workspaceId, proposal.id, lang) : undefined
      if (result && result.action?.undo_until) setAnswered(result.action.undo_until)
    } catch {
      setProblem(true)
      setAttempt((n) => n + 1)
    } finally {
      setBusy(false)
    }
  }
  const decline = async () => {
    setProblem(false)
    try {
      if (onDecline) await onDecline(proposal)
      else if (workspaceId) await moneyApi.decline(workspaceId, proposal.id, lang)
    } catch {
      setProblem(true)
    }
  }
  const undo = async () => {
    if (!action) return
    setProblem(false)
    try {
      if (onUndo) await onUndo(action.id, proposal)
      else if (workspaceId) await moneyApi.undo(workspaceId, action.id, lang)
    } catch {
      setProblem(true)
    }
  }

  // What the proposal rests on.
  const named = proposal.evidence.offer_ids.map((id) => offers.find((o) => o.id === id)).filter((o): o is CardOffer => Boolean(o))
  const unnamed = proposal.evidence.offer_ids.length - named.length + proposal.evidence.fact_ids.length
  const chip = 'inline-flex max-w-full items-center gap-1 rounded-full bg-cloud px-2 py-[3px] text-[0.7rem] leading-none text-quiet ring-1 ring-line'

  const badge =
    status === 'done' ? (
      <span className="grid size-5 shrink-0 place-items-center rounded-full bg-profit text-white">
        <Check className="size-3" strokeWidth={3.5} aria-hidden="true" />
      </span>
    ) : status === 'executing' || status === 'approved' ? (
      <Loader2 className="size-4 shrink-0 animate-spin text-violet" aria-hidden="true" />
    ) : status === 'declined' ? (
      <CircleSlash className="size-4 shrink-0 text-quiet" aria-hidden="true" />
    ) : status === 'undone' ? (
      <RotateCcw className="size-4 shrink-0 text-quiet" aria-hidden="true" />
    ) : status === 'failed' ? (
      <TriangleAlert className="size-4 shrink-0 text-loss" aria-hidden="true" />
    ) : null

  const heading = (
    <div className="min-w-0 flex-1">
      <div className="flex items-center gap-1.5">
        <span className="rounded-full bg-cloud px-2 py-[3px] text-[0.66rem] leading-none font-medium text-quiet ring-1 ring-line">
          {t(`money.lane.${proposal.lane}`)}
        </span>
        {proposal.tier === 'auto' && (
          <span className="inline-flex items-center gap-1 rounded-full bg-brand-wash px-2 py-[3px] text-[0.66rem] leading-none font-medium text-brand-ink">
            <ShieldCheck className="size-3" aria-hidden="true" />
            <span className="sr-only">{t('money.card.mandate.auto')}</span>
          </span>
        )}
        {!open && badge}
        <span className="ml-auto" />
        {worth && (
          <span
            className={cn(
              'num min-w-0 truncate rounded-full px-2.5 py-1 text-[0.76rem] leading-none font-semibold',
              neutral ? 'bg-cloud text-ink ring-1 ring-line' : 'bg-brand-wash text-brand-ink ring-1 ring-brand-strong/25',
              (status === 'declined' || status === 'undone') && 'opacity-60',
            )}
          >
            {worth}
          </span>
        )}
        {onToggle && <ChevronDown className={cn('size-4 shrink-0 text-quiet transition-transform duration-300', open && 'rotate-180')} aria-hidden="true" />}
      </div>
      <h3 className="mt-2 flex items-center gap-2 font-heading text-[0.98rem] leading-snug font-semibold text-ink">
        <MerchantLogo name={brandIn(proposal)} size={22} />
        <span className={cn('min-w-0', !open && 'truncate')}>{proposal.title}</span>
      </h3>
    </div>
  )

  return (
    <article
      data-proposal={proposal.id}
      data-status={status}
      className={cn(
        'rounded-2xl border bg-white text-left shadow-card transition-[box-shadow,border-color] duration-500',
        fresh ? 'border-violet/50 ring-4 ring-violet/12' : 'border-line',
        className,
      )}
    >
      {onToggle ? (
        <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full items-start rounded-2xl px-4 pt-3 pb-3 text-left">
          {heading}
        </button>
      ) : (
        <div className="flex items-start px-4 pt-3 pb-3">{heading}</div>
      )}

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="body"
            initial={still ? false : { height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={still ? { opacity: 0 } : { height: 0, opacity: 0 }}
            transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden"
          >
            {/* The chain, one step at a time: four small tabs and one sentence. */}
            <div className="mx-4 border-t border-line pt-3 pb-3">
              <div role="tablist" aria-label={t('money.card.chain')} className="flex items-center">
                {STEPS.map((key, index) => {
                  const active = key === step
                  return (
                    <Fragment key={key}>
                      {index > 0 && <span aria-hidden="true" className={cn('h-px min-w-2 flex-1', index <= STEPS.indexOf(step) ? 'bg-ink/35' : 'bg-line')} />}
                      <button
                        type="button"
                        role="tab"
                        aria-selected={active}
                        title={t(`money.card.step.${key}`)}
                        onClick={() => setPicked(key)}
                        className={cn(
                          'flex shrink-0 items-center gap-1.5 rounded-full py-1 pl-1 transition-colors',
                          active ? 'bg-cloud pr-3 ring-1 ring-line' : 'pr-1 hover:bg-cloud',
                        )}
                      >
                        <span
                          className={cn(
                            'num grid size-5 place-items-center rounded-full text-[0.68rem] leading-none font-semibold',
                            active ? (key === 'action' ? 'bg-brand text-on-brand' : 'bg-ink text-white') : 'bg-white text-quiet ring-1 ring-line',
                          )}
                        >
                          {index + 1}
                        </span>
                        <span className={cn('text-[0.78rem] leading-none font-semibold text-ink', !active && 'sr-only')}>{t(`money.card.step.${key}`)}</span>
                      </button>
                    </Fragment>
                  )
                })}
              </div>
              <p role="tabpanel" className="mt-2.5 min-h-[2.5rem] text-[0.88rem] leading-snug text-ink">
                {proposal.steps[step]}
              </p>
              {step === 'analysis' && (
                <ul className="mt-2 flex flex-wrap items-center gap-1.5" aria-label={t('money.card.evidence')}>
                  {proposal.evidence.txn_ids.length > 0 && (
                    <li className={chip}>
                      <ReceiptText className="size-3" aria-hidden="true" />
                      {t('money.card.txns', { n: proposal.evidence.txn_ids.length })}
                    </li>
                  )}
                  {named.map((offer) => (
                    <li key={offer.id}>
                      <a href={offer.url} target="_blank" rel="noreferrer" className={cn(chip, 'hover:text-ink')}>
                        <Globe className="size-3 text-sky" aria-hidden="true" />
                        <span className="mono truncate text-[0.66rem]">{site(offer.url)}</span>
                        <span className="num">{fullDate(offer.as_of)}</span>
                      </a>
                    </li>
                  ))}
                  {unnamed > 0 && (
                    <li className={chip}>
                      <Globe className="size-3" aria-hidden="true" />
                      {t('money.card.sources', { n: unnamed })}
                    </li>
                  )}
                  {proposal.evidence.figures
                    .filter((figure) => figure.key !== 'bank_score')
                    .slice(0, 2)
                    .map((figure) => (
                    <li key={figure.label} className={chip}>
                      <span className="truncate">{figure.label}</span>
                      <span className="num font-medium text-ink">{figureText(figure, lang)}</span>
                    </li>
                  ))}
                </ul>
              )}
              {step === 'decision' && scored && (
                <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-violet-wash px-2.5 py-1 text-[0.76rem] leading-none font-medium text-violet-ink">
                  <Gauge className="size-3.5 shrink-0" aria-hidden="true" />
                  {t('money.card.score', { n: scored.value })}
                </p>
              )}
              {step === 'decision' && proposal.risks.length > 0 && (
                <p className="mt-2 flex items-start gap-1.5 text-[0.76rem] leading-snug text-quiet">
                  <TriangleAlert className="mt-[1px] size-3.5 shrink-0 text-gold" aria-hidden="true" />
                  <span className="line-clamp-2">{proposal.risks[0]}</span>
                </p>
              )}
            </div>

            {/* The pen, or what happened after it. */}
            <div className="rounded-b-2xl border-t border-line bg-cloud/70 px-4 py-2.5">
              {blocked ? (
                <p className="flex items-start gap-2 text-[0.8rem] leading-snug text-quiet">
                  <ShieldOff className="mt-[1px] size-4 shrink-0 text-ink" aria-hidden="true" />
                  {t('money.card.mandate.never')}
                </p>
              ) : status === 'proposed' ? (
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <HoldButton
                      key={attempt}
                      label={t('money.card.hold')}
                      holdingLabel={t('money.card.holding')}
                      doneLabel={t('money.card.approved')}
                      confirmLabel={t('money.card.hold.confirm')}
                      cancelledLabel={t('money.card.hold.cancelled')}
                      hint={t('money.card.hold.hint')}
                      onApprove={() => void approve()}
                      disabled={busy}
                    />
                    <button
                      type="button"
                      onClick={() => void decline()}
                      className="inline-flex h-11 items-center rounded-full px-4 text-[0.86rem] font-medium text-quiet hover:bg-white hover:text-ink"
                    >
                      {t('money.card.later')}
                    </button>
                  </div>
                  {proposal.tier === 'auto' && (
                    <p className="mt-2 flex items-center gap-1.5 text-[0.74rem] text-brand-ink">
                      <ShieldCheck className="size-3.5 shrink-0" aria-hidden="true" />
                      {t('money.card.mandate.auto')}
                    </p>
                  )}
                </div>
              ) : status === 'approved' || (status === 'executing' && !action) ? (
                <p className="flex items-center gap-2 text-[0.82rem] font-medium text-ink">
                  <Loader2 className="size-4 animate-spin text-violet" aria-hidden="true" />
                  {t('money.card.state.approved')}
                </p>
              ) : status === 'executing' && action ? (
                <div>
                  <p className="flex items-center gap-2 text-[0.8rem] font-semibold text-ink">
                    <Loader2 className="size-4 animate-spin text-violet" aria-hidden="true" />
                    {t('money.card.state.executing')}
                  </p>
                  <ActionSteps action={action} className="mt-2" />
                </div>
              ) : status === 'done' ? (
                <div className="space-y-2.5">
                  {action?.receipt ? (
                    <ReceiptBlock receipt={action.receipt} className="bg-white" />
                  ) : (
                    <p className="flex items-center gap-2 text-[0.82rem] font-semibold text-ink">
                      <span className="grid size-4 place-items-center rounded-full bg-profit text-white">
                        <Check className="size-2.5" strokeWidth={3.5} aria-hidden="true" />
                      </span>
                      {t('money.card.state.done')}
                    </p>
                  )}
                  {action && left > 0 && (
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => void undo()}
                        className="inline-flex h-9 items-center gap-1.5 rounded-full bg-white px-3.5 text-[0.82rem] font-medium text-ink ring-1 ring-line hover:bg-cloud"
                      >
                        <Undo2 className="size-3.5" aria-hidden="true" />
                        {t('money.card.undo')}
                      </button>
                      <span className="num text-[0.74rem] text-quiet">{t('money.card.undo.left', { time: clock(left) })}</span>
                    </div>
                  )}
                </div>
              ) : (
                <p className={cn('flex items-start gap-2 text-[0.8rem] leading-snug', status === 'failed' ? 'text-loss' : 'text-quiet')}>
                  {status === 'failed' ? (
                    <TriangleAlert className="mt-[1px] size-4 shrink-0" aria-hidden="true" />
                  ) : status === 'undone' ? (
                    <RotateCcw className="mt-[1px] size-4 shrink-0" aria-hidden="true" />
                  ) : (
                    <CircleSlash className="mt-[1px] size-4 shrink-0" aria-hidden="true" />
                  )}
                  {t(`money.card.state.${status}`)}
                </p>
              )}
              {problem && (
                <p role="alert" className="mt-2 text-[0.76rem] text-loss">
                  {t('money.card.problem')}
                </p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </article>
  )
}
