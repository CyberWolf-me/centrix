// The first view: the health score, the month in four figures, what Mizon suggests and the
// practice bank's accounts.

import { ArrowRight, CreditCard, LayoutDashboard, PiggyBank, Vault } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Mizon, MizonSays } from '@/components/brand/mizon'
import { money, number, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { BankAccount, HealthScore } from '@/lib/money'
import { cn } from '@/lib/utils'
import { profileName, useWorkspaceData, waiting } from '@/lib/workspace'
import { viewPath } from './nav'
import Month from './month'
import { Card, Empty, ProposalRow, Stat, ViewHead } from './parts'

/** The score as a ring that fills, with what it is made of beside it. */
function Health({ health }: { health: HealthScore }) {
  const { t } = useTranslation()
  const still = useReducedMotion()
  const radius = 52
  const round = 2 * Math.PI * radius
  const share = Math.max(0, Math.min(1, health.points / 100))
  return (
    <Card tone="ink" className="relative overflow-hidden">
      <div className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(110%_90%_at_100%_0%,#000_5%,transparent_70%)]" />
      <div className="relative flex flex-wrap items-center gap-x-8 gap-y-6">
        <div className="relative grid size-36 shrink-0 place-items-center">
          <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden="true">
            <circle cx="60" cy="60" r={radius} fill="none" stroke="rgb(255 255 255 / 0.12)" strokeWidth="10" />
            <motion.circle
              cx="60"
              cy="60"
              r={radius}
              fill="none"
              stroke="var(--brand-bright)"
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={round}
              initial={{ strokeDashoffset: still ? round * (1 - share) : round }}
              animate={{ strokeDashoffset: round * (1 - share) }}
              transition={{ duration: 1.1, ease: [0.2, 0.8, 0.2, 1] }}
            />
          </svg>
          <p className="text-center">
            <span className="figure block text-[2.6rem] leading-none font-semibold text-white">{number(health.points)}</span>
            <span className="mt-1 block text-[0.74rem] text-white/60">{t('ws.health.of')}</span>
          </p>
        </div>
        <div className="min-w-0 flex-1 basis-64">
          <p className="text-[0.7rem] font-semibold tracking-[0.14em] text-white/55 uppercase">{t('ws.health')}</p>
          <ul className="mt-3 space-y-2.5">
            {health.parts.map((part) => (
              <li key={part.key}>
                <div className="flex items-baseline justify-between gap-3 text-[0.86rem]">
                  <span className="text-white/85">{t(`ws.health.part.${part.key}`, { defaultValue: part.key })}</span>
                  <span className="figure text-white/60">
                    {number(part.points)} / {number(part.max)}
                  </span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white/10" aria-hidden="true">
                  <div className="h-full rounded-full bg-brand-bright" style={{ width: `${part.max ? Math.min(100, (part.points / part.max) * 100) : 0}%` }} />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[0.78rem] text-white/50">{t('ws.health.note')}</p>
        </div>
      </div>
    </Card>
  )
}

const ACCOUNT_ICON = { card: CreditCard, deposit: Vault, pot: PiggyBank } as const

function Account({ account }: { account: BankAccount }) {
  const { t } = useTranslation()
  const lang = useLang()
  const Icon = ACCOUNT_ICON[account.kind] ?? CreditCard
  return (
    <li className="flex items-center gap-3 rounded-[14px] border border-line bg-cloud px-3.5 py-3">
      <span className={cn('grid size-9 shrink-0 place-items-center rounded-full', account.kind === 'card' ? 'bg-ink text-brand' : 'bg-brand text-on-brand')} aria-hidden="true">
        <Icon className="size-4.5" strokeWidth={1.75} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[0.94rem] font-semibold text-ink">{account.name || t(`ws.account.${account.kind}`)}</span>
        <span className="block truncate text-[0.8rem] text-quiet">
          {[account.bank, account.rate ? t('ws.account.rate', { rate: `${number(account.rate, Number.isInteger(account.rate) ? 0 : 1)}%` }) : ''].filter(Boolean).join(' · ')}
        </span>
      </span>
      <span className="figure shrink-0 text-[1rem] font-semibold text-ink">{money(account.balance, lang)}</span>
    </li>
  )
}

export default function Overview() {
  const { t } = useTranslation()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const name = profileName(workspace)
  const { summary, idle, debt, health } = workspace
  const open = waiting(workspace.proposals)
  const accounts = workspace.accounts.filter((account) => account.status !== 'closed')

  // A person's main screen is the month against the salary.
  if (workspace.kind !== 'business')
    return (
      <>
        <ViewHead icon={<LayoutDashboard strokeWidth={1.75} />} kicker={t('ws.over.kicker')} title={name ? t('ws.over.title', { name }) : t('ws.over.title.plain')} />
        <Month />
      </>
    )

  return (
    <>
      <ViewHead
        icon={<LayoutDashboard strokeWidth={1.75} />}
        kicker={t('ws.over.kicker')}
        title={name ? t('ws.over.title', { name }) : t('ws.over.title.plain')}
        lead={t('ws.over.lead')}
      />

      {!summary && !workspace.run ? (
        <div className="flex flex-wrap items-end gap-4">
          <Mizon mood="idle" size={110} look="right" />
          <MizonSays tail="left" className="mb-8 max-w-[26rem]">
            {t('ws.over.empty')}
            <Link to={`/w/${id}/run`} className="mt-3 flex w-fit items-center gap-2 rounded-full bg-brand px-4 py-2 text-[0.92rem] font-semibold text-on-brand hover:bg-brand-hover">
              {t('ws.over.start')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </MizonSays>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
          <div className="space-y-4">
            {health && <Health health={health} />}
            <Card>
              <div className="grid gap-x-6 gap-y-6 sm:grid-cols-2">
                <Stat label={t('ws.tile.income')} value={summary?.income_monthly ?? null} />
                <Stat label={t('ws.tile.outflow')} value={summary?.outflow_monthly ?? null} />
                <Stat label={t('ws.tile.saved')} value={summary?.savings_rate ?? null} share />
                <Stat
                  label={t('ws.tile.debt')}
                  value={debt?.dsti_all ?? null}
                  share
                  note={debt ? t('ws.tile.debt.note', { cap: percent(debt.cap) }) : undefined}
                />
              </div>
            </Card>
            {idle && (
              <Card tone={idle.idle > 0 ? 'wash' : 'paper'}>
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <Stat
                    label={t('ws.tile.idle')}
                    value={idle.idle}
                    note={idle.idle > 0 ? t('ws.tile.idle.note', { days: idle.days }) : t('ws.tile.idle.none')}
                  />
                  {workspace.kind !== 'business' && (
                    <Link
                      to={viewPath(id, 'savings')}
                      className="group inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 text-[0.9rem] font-semibold text-white transition-colors hover:bg-ink-soft"
                    >
                      {t('ws.view.savings')}
                      <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                    </Link>
                  )}
                </div>
              </Card>
            )}
          </div>

          <div className="space-y-4">
            <Card
              title={t('ws.over.proposals')}
              action={
                workspace.proposals.length > 0 ? (
                  <Link to={viewPath(id, 'actions')} className="shrink-0 rounded-full px-2.5 py-1 text-[0.84rem] font-medium text-ink hover:bg-frost">
                    {t('ws.over.proposals.all')}
                  </Link>
                ) : undefined
              }
            >
              {open.length ? (
                <ul className="space-y-2">
                  {open.slice(0, 4).map((proposal) => (
                    <li key={proposal.id}>
                      <ProposalRow proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} />
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>{t('ws.over.proposals.none')}</Empty>
              )}
            </Card>
            {accounts.length > 0 && (
              <Card title={t('ws.over.accounts')} hint={t('ws.over.accounts.note')}>
                <ul className="space-y-2">
                  {accounts.map((account) => (
                    <Account key={account.id} account={account} />
                  ))}
                </ul>
              </Card>
            )}
          </div>
        </div>
      )}
    </>
  )
}
