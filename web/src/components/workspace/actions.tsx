// With your permission: the proposals waiting for an answer, the ones already decided, the log
// of what was carried out in the practice bank, and what Centrix may do alone.

import { useMutation } from '@tanstack/react-query'
import { Check, ChevronDown, ShieldCheck, SlidersHorizontal } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation } from 'react-router-dom'
import { ProposalCard, ReceiptBlock } from '@/components/proposal/card'
import { MerchantLogo } from '@/components/brand/merchant'
import { brandIn } from '@/lib/brands'
import { number, parseNumber } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { moneyApi, type Action, type ActionType, type MandateRule, type Tier } from '@/lib/money'
import { cn } from '@/lib/utils'
import { shortDate, useRefreshWorkspace, useWorkspaceData, waiting, type WorkspaceData } from '@/lib/workspace'
import { Card, Empty, ViewHead } from './parts'

const TIERS: Tier[] = ['auto', 'ask', 'never']

function Mandate({ workspace }: { workspace: WorkspaceData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  // The owner's edits on top of what the server has; cleared once the server has them.
  const [edits, setEdits] = useState<Partial<Record<ActionType, MandateRule>>>({})
  const [saved, setSaved] = useState(false)
  const [shown, setShown] = useState(false)
  const rules = workspace.mandate.map((rule) => edits[rule.action_type] ?? rule)
  const save = useMutation({
    mutationFn: (next: MandateRule[]) => moneyApi.setMandate(id, next, lang),
    onSuccess: () => {
      setEdits({})
      setSaved(true)
      refresh()
    },
  })
  const change = (rule: MandateRule) => {
    const next = { ...edits, [rule.action_type]: rule }
    setEdits(next)
    setSaved(false)
    save.mutate(workspace.mandate.map((item) => next[item.action_type] ?? item))
  }

  const count = (tier: MandateRule['tier']) => rules.filter((rule) => rule.tier === tier).length
  if (!shown)
    return (
      <button
        type="button"
        onClick={() => setShown(true)}
        aria-expanded={false}
        className="flex w-full items-center gap-3 rounded-[20px] border border-line bg-white p-5 text-left shadow-card hover:border-ink/25"
      >
        <span className="grid size-9 shrink-0 place-items-center rounded-[11px] bg-cloud text-ink ring-1 ring-line">
          <SlidersHorizontal className="size-4" aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[1.02rem] font-semibold text-ink">{t('ws.mandate')}</span>
          <span className="mt-1 flex flex-wrap gap-1.5 text-[0.76rem] font-medium">
            <span className="rounded-full bg-brand px-2 py-0.5 text-on-brand">{t('ws.mandate.auto')} · {count('auto')}</span>
            <span className="rounded-full bg-cloud px-2 py-0.5 text-ink ring-1 ring-line">{t('ws.mandate.ask')} · {count('ask')}</span>
            <span className="rounded-full bg-ink px-2 py-0.5 text-white">{t('ws.mandate.never')} · {count('never')}</span>
          </span>
        </span>
        <ChevronDown className="size-4 shrink-0 text-quiet" aria-hidden="true" />
      </button>
    )

  return (
    <Card
      title={t('ws.mandate')}
      action={
        saved ? (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-profit-wash px-2.5 py-1 text-[0.78rem] font-semibold text-profit" role="status">
            <Check className="size-3.5" aria-hidden="true" />
            {t('ws.mandate.saved')}
          </span>
        ) : undefined
      }
    >
      <ul className="divide-y divide-line/70">
        {rules.map((rule) => (
          <li key={rule.action_type} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
            <p className="min-w-0 flex-1 basis-44 text-[0.94rem] font-medium text-ink">{t(`ws.action.${rule.action_type}`, { defaultValue: rule.action_type })}</p>
            <div className="flex flex-wrap items-center gap-2">
              {rule.tier === 'auto' && (
                <label className="flex items-center gap-1.5 text-[0.8rem] text-quiet">
                  <span className="sr-only">{t('ws.mandate.limit.label')}</span>
                  ≤
                  <input
                    inputMode="numeric"
                    defaultValue={number(rule.limit)}
                    key={rule.limit}
                    aria-label={t('ws.mandate.limit.label')}
                    onBlur={(event) => {
                      const value = parseNumber(event.target.value)
                      if (value !== null && value >= 0 && value !== rule.limit) change({ ...rule, limit: Math.round(value) })
                    }}
                    className="figure h-8 w-28 rounded-full border border-line bg-cloud px-3 text-right text-[0.86rem] text-ink focus:border-ink/40 focus:outline-none"
                  />
                </label>
              )}
              <div role="group" aria-label={t(`ws.action.${rule.action_type}`, { defaultValue: rule.action_type })} className="inline-flex rounded-full bg-ink/[0.06] p-0.5">
                {TIERS.map((tier) => (
                  <button
                    key={tier}
                    type="button"
                    aria-pressed={rule.tier === tier}
                    onClick={() => rule.tier !== tier && change({ ...rule, tier })}
                    className={cn(
                      'rounded-full px-3 py-1 text-[0.8rem] font-medium transition-colors',
                      rule.tier === tier
                        ? tier === 'auto'
                          ? 'bg-brand text-on-brand'
                          : tier === 'never'
                            ? 'bg-ink text-white'
                            : 'bg-white text-ink shadow-[0_1px_2px_rgb(20_24_51/0.12)]'
                        : 'text-quiet hover:text-ink',
                    )}
                  >
                    {t(`ws.mandate.${tier}`)}
                  </button>
                ))}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}

const LOG_TONE: Record<Action['status'], string> = {
  running: 'bg-violet-wash text-violet-ink',
  done: 'bg-profit-wash text-profit',
  undone: 'bg-frost text-quiet',
  failed: 'bg-loss-wash text-loss',
}
const LOG_STATUS = { running: 'executing', done: 'done', undone: 'undone', failed: 'failed' } as const

function LogRow({ action }: { action: Action }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [open, setOpen] = useState(false)
  return (
    <li className="py-3">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center gap-3 text-left">
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-2 text-[0.94rem] font-medium text-ink">
            <MerchantLogo name={brandIn({ title: action.title || action.receipt?.title, params: action.params })} size={20} />
            <span className="min-w-0 truncate">{action.title || action.receipt?.title || t(`ws.action.${action.type}`, { defaultValue: action.type })}</span>
          </span>
          <span className="block truncate text-[0.8rem] text-quiet">
            {[action.created_at ? shortDate(action.created_at, lang) : '', action.decided_by ? t(`ws.act.by.${action.decided_by}`) : '', action.receipt?.reference ?? '']
              .filter(Boolean)
              .join(' · ')}
          </span>
        </span>
        <span className={cn('shrink-0 rounded-full px-2.5 py-0.5 text-[0.76rem] font-semibold', LOG_TONE[action.status])}>{t(`ws.status.${LOG_STATUS[action.status]}`)}</span>
      </button>
      {open && action.receipt && <ReceiptBlock receipt={action.receipt} className="mt-3" />}
    </li>
  )
}

export default function Actions() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const location = useLocation()
  const open = waiting(workspace.proposals)
  const decided = workspace.proposals.filter((proposal) => proposal.status !== 'proposed').sort((a, b) => (b.decided_at ?? '').localeCompare(a.decided_at ?? ''))
  const [shown, setShown] = useState<Record<number, boolean>>({})
  const [now] = useState(() => Date.now())
  // One waiting proposal is open at a time: the one a link names, else the first (0: none).
  const [chosen, setOpenId] = useState<number | null>(null)
  const openId = chosen ?? (location.hash.startsWith('#p') ? Number(location.hash.slice(2)) : (open[0]?.id ?? 0))
  const actionOf = (proposalId: number) => workspace.actions.filter((action) => action.proposal_id === proposalId).sort((a, b) => b.id - a.id)[0] ?? null
  // Done a moment ago and still undoable: these stay open, above everything else.
  const undoable = (proposalId: number) => {
    const action = actionOf(proposalId)
    return !!action && action.status === 'done' && !!action.undo_until && Date.parse(action.undo_until) > now
  }
  const justDone = decided.filter((proposal) => undoable(proposal.id))
  const earlier = decided.filter((proposal) => !undoable(proposal.id))

  // A link from another view names the proposal: bring it into sight.
  const target = location.hash.startsWith('#p') ? Number(location.hash.slice(2)) : null
  useEffect(() => {
    if (target) document.getElementById(`p${target}`)?.scrollIntoView({ block: 'center' })
  }, [target])

  return (
    <>
      <ViewHead icon={<ShieldCheck strokeWidth={1.75} />} kicker={t('ws.view.actions')} title={t('ws.act.title')} lead={t('ws.act.lead')} />
      <div className="grid grid-cols-1 gap-4 @5xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          {justDone.length > 0 && (
            <section>
              <h2 className="mb-3 text-[1.08rem] font-semibold text-ink">{t('ws.act.fresh')}</h2>
              <ul className="space-y-3">
                {justDone.map((proposal) => (
                  <li key={proposal.id} id={`p${proposal.id}`} className="scroll-mt-24">
                    <ProposalCard
                      proposal={proposal}
                      lang={lang}
                      workspaceId={id}
                      action={actionOf(proposal.id)}
                      offers={workspace.offers}
                      open={shown[proposal.id] ?? true}
                      onToggle={() => setShown((was) => ({ ...was, [proposal.id]: !(was[proposal.id] ?? true) }))}
                    />
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <h2 className="mb-3 text-[1.08rem] font-semibold text-ink">{t('ws.act.waiting')}</h2>
            {open.length ? (
              <ul className="space-y-3">
                {open.map((proposal) => (
                  <li key={proposal.id} id={`p${proposal.id}`} className="scroll-mt-24">
                    <ProposalCard
                      proposal={proposal}
                      lang={lang}
                      workspaceId={id}
                      action={actionOf(proposal.id)}
                      offers={workspace.offers}
                      open={proposal.id === openId}
                      onToggle={() => setOpenId(proposal.id === openId ? 0 : proposal.id)}
                    />
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>{t('ws.act.waiting.none')}</Empty>
            )}
          </section>
          {earlier.length > 0 && (
            <section>
              <h2 className="mb-3 text-[1.08rem] font-semibold text-ink">{t('ws.act.decided')}</h2>
              <ul className="space-y-3">
                {earlier.map((proposal) => (
                  <li key={proposal.id} id={`p${proposal.id}`} className="scroll-mt-24">
                    <ProposalCard
                      proposal={proposal}
                      lang={lang}
                      workspaceId={id}
                      action={actionOf(proposal.id)}
                      offers={workspace.offers}
                      open={shown[proposal.id] ?? target === proposal.id}
                      onToggle={() => setShown((was) => ({ ...was, [proposal.id]: !(was[proposal.id] ?? target === proposal.id) }))}
                    />
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <div className="space-y-4">
          {workspace.mandate.length > 0 && <Mandate workspace={workspace} />}
          <Card title={t('ws.act.log')}>
            {workspace.actions.length ? (
              <ul className="divide-y divide-line/70">
                {[...workspace.actions]
                  .sort((a, b) => b.id - a.id)
                  .map((action) => (
                    <LogRow key={action.id} action={action} />
                  ))}
              </ul>
            ) : (
              <Empty>{t('ws.act.log.none')}</Empty>
            )}
          </Card>
        </div>
      </div>
    </>
  )
}
