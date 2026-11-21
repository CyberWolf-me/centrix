// The proposals window: the cards land one by one as Centrix makes them. One card is open at a
// time (the one that just landed, or the one the visitor picked); the others keep their heading
// and impact, so the whole list stays in view.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { type ReactNode, useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Lightbulb } from 'lucide-react'
import { type CardOffer, ProposalCard } from '@/components/proposal/card'
import type { Lang } from '@/lib/api'
import { number } from '@/lib/format'
import type { Proposal } from '@/lib/money'
import type { ActionRun } from './model'
import { Empty, Window } from './window'

/**
 * A card landing in the list: the spring of Magic UI's animated-list item (components/ui/animated-list.tsx),
 * without its `layout`, which would stretch a card while it unfolds.
 */
function Landing({ children }: { children: ReactNode }) {
  const still = useReducedMotion() ?? false
  return (
    <motion.div
      initial={still ? false : { scale: 0.9, opacity: 0, y: 18 }}
      animate={{ scale: 1, opacity: 1, y: 0 }}
      exit={{ opacity: 0 }}
      transition={{ type: 'spring', stiffness: 350, damping: 34 }}
      style={{ originY: 0 }}
      className="w-full"
    >
      {children}
    </motion.div>
  )
}

export function ProposalsWindow({
  proposals,
  actions,
  offers,
  undoUntil,
  openId,
  freshId,
  lang,
  active,
  natural = false,
  onOpen,
  onApprove,
  onDecline,
  onUndo,
  className,
}: {
  proposals: Proposal[]
  actions: ActionRun[]
  offers: CardOffer[]
  /** Until when each action can be undone, by action id. */
  undoUntil: Record<number, string | null>
  openId: number | null
  freshId: number | null
  lang: Lang
  active: boolean
  /** The window is as tall as its cards (the phone), instead of scrolling inside. */
  natural?: boolean
  onOpen: (id: number | null) => void
  onApprove: (proposal: Proposal) => Promise<{ action?: { undo_until?: string | null } } | void>
  onDecline: (proposal: Proposal) => Promise<unknown> | void
  onUndo: (actionId: number, proposal: Proposal) => Promise<unknown> | void
  className?: string
}) {
  const { t } = useTranslation()
  const list = useRef<HTMLDivElement>(null)
  const still = useReducedMotion() ?? false

  // The open card comes into view (after it has had time to unfold).
  useEffect(() => {
    if (openId === null || natural) return
    const timer = window.setTimeout(() => {
      const box = list.current
      const card = box?.querySelector<HTMLElement>(`[data-proposal="${openId}"]`)
      if (!box || !card) return
      const top = card.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop
      box.scrollTo({ top: Math.max(0, top - 10), behavior: still ? 'auto' : 'smooth' })
    }, 420)
    return () => window.clearTimeout(timer)
  }, [openId, natural, proposals.length, still])

  // While the open card's action runs, its steps, then its receipt and Undo, stay in view.
  const running = openId === null ? null : ([...actions].reverse().find((a) => a.proposal_id === openId) ?? null)
  const progress = running ? `${running.id}:${running.status}:${running.at}` : ''
  useEffect(() => {
    if (!progress || openId === null || natural) return
    const timer = window.setTimeout(() => {
      const box = list.current
      const card = box?.querySelector<HTMLElement>(`[data-proposal="${openId}"]`)
      if (!box || !card) return
      const below = card.getBoundingClientRect().bottom - box.getBoundingClientRect().bottom
      if (below > 0) box.scrollBy({ top: below + 10, behavior: still ? 'auto' : 'smooth' })
    }, 380)
    return () => window.clearTimeout(timer)
  }, [progress, openId, natural, still])

  return (
    <Window
      id="proposals"
      title={t('money.win.proposals')}
      icon={<Lightbulb className="size-4" aria-hidden="true" />}
      status={proposals.length ? <span className="num">{number(proposals.length)}</span> : null}
      active={active}
      className={className}
      bodyClassName="bg-cloud/60"
    >
      {proposals.length === 0 ? (
        <Empty>{t('money.proposals.empty')}</Empty>
      ) : (
        <div ref={list} className={natural ? 'p-2.5' : 'h-full overflow-y-auto overscroll-contain p-2.5 [scrollbar-width:thin]'}>
          <div className="flex flex-col gap-2.5">
            <AnimatePresence initial={false}>
              {proposals.map((proposal) => {
                const action = [...actions].reverse().find((a) => a.proposal_id === proposal.id) ?? null
                return (
                  <Landing key={proposal.id}>
                    <div data-anchor={proposal.id === freshId ? 'proposal-fresh' : undefined}>
                      <ProposalCard
                        proposal={proposal}
                        lang={lang}
                        action={action}
                        undoUntil={action ? undoUntil[action.id] : undefined}
                        offers={offers}
                        open={proposal.id === openId}
                        onToggle={() => onOpen(proposal.id === openId ? null : proposal.id)}
                        fresh={proposal.id === freshId}
                        onApprove={onApprove}
                        onDecline={onDecline}
                        onUndo={onUndo}
                      />
                    </div>
                  </Landing>
                )
              })}
            </AnimatePresence>
          </div>
        </div>
      )}
    </Window>
  )
}
