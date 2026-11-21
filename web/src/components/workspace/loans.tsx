// Debts and loans: how much of the income goes to payments against the Central Bank's limit,
// what is owed either way, how a bank may see this person, and the loans found.

import { HandCoins } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { TickMeter } from '@/components/watermelon/credit-usage-card'
import { MerchantLogo } from '@/components/brand/merchant'
import { money, number, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { DebtLoad, Obligation, ScoreEstimate } from '@/lib/money'
import { cn } from '@/lib/utils'
import { shortDate, useWorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, Few, OfferRow, ProposalRow, ViewHead } from './parts'

function Load({ debt }: { debt: DebtLoad }) {
  const { t } = useTranslation()
  const lang = useLang()
  const over = debt.dsti_all > debt.cap
  return (
    <Card>
      <p className="text-[0.7rem] font-semibold tracking-[0.14em] text-quiet uppercase">{t('ws.loan.load')}</p>
      <p className={cn('figure mt-2 text-[clamp(2.2rem,4vw,3rem)] leading-none font-semibold', over ? 'text-loss' : 'text-ink')}>{percent(debt.dsti_all)}</p>
      <TickMeter
        className="mt-5"
        max={1}
        value={Math.min(1, debt.dsti_all)}
        zones={[
          { until: debt.cap * 0.7, solid: 'bg-profit', faint: 'bg-profit/20' },
          { until: debt.cap, solid: 'bg-gold', faint: 'bg-gold/25' },
          { until: 1.01, solid: 'bg-loss', faint: 'bg-loss/20' },
        ]}
      />
      <p className="mt-3 text-[0.86rem] text-quiet">{t('ws.loan.cap', { cap: percent(debt.cap) })}</p>
      <dl className="mt-5 space-y-2 border-t border-line pt-4 text-[0.9rem]">
        <dt className="font-medium text-ink">{t('ws.loan.room')}</dt>
        <div className="flex justify-between gap-4">
          <dd className="text-quiet">{t('ws.loan.room.confirmed')}</dd>
          <dd className="figure font-medium text-ink">{money(debt.room_payment_confirmed, lang)}</dd>
        </div>
        <div className="flex justify-between gap-4">
          <dd className="text-quiet">{t('ws.loan.room.all')}</dd>
          <dd className="figure font-medium text-ink">{money(debt.room_payment_all, lang)}</dd>
        </div>
      </dl>
    </Card>
  )
}

const BAND_TONE = { strong: 'bg-profit-wash text-profit', fair: 'bg-gold-wash text-gold-ink', weak: 'bg-loss-wash text-loss' } as const

function Score({ score }: { score: ScoreEstimate }) {
  const { t } = useTranslation()
  return (
    <Card title={t('ws.score')} hint={t('ws.score.note')}>
      <div className="flex items-center gap-4">
        <p className="figure text-[2.4rem] leading-none font-semibold text-ink">
          {number(score.points)}
          <span className="ml-1 text-[0.9rem] font-medium text-quiet">/ 100</span>
        </p>
        <span className={cn('rounded-full px-3 py-1 text-[0.84rem] font-semibold', BAND_TONE[score.band] ?? BAND_TONE.fair)}>{t(`ws.score.band.${score.band}`)}</span>
      </div>
      <ul className="mt-4 space-y-1.5">
        {score.factors.map((factor) => (
          <li key={factor.key} className="flex items-center gap-2.5 text-[0.9rem] text-ink">
            <span
              className={cn('grid size-5 shrink-0 place-items-center rounded-full text-[0.8rem] font-bold', factor.effect === '+' ? 'bg-profit-wash text-profit' : 'bg-loss-wash text-loss')}
              aria-hidden="true"
            >
              {factor.effect === '+' ? '+' : '−'}
            </span>
            {t(`ws.score.factor.${factor.key}`, { defaultValue: factor.key })}
          </li>
        ))}
      </ul>
    </Card>
  )
}

export function ObligationRow({ item }: { item: Obligation }) {
  const { t } = useTranslation()
  const lang = useLang()
  const mine = item.kind === 'lent' || item.kind === 'receivable'
  return (
    <li className="flex items-center gap-3 py-2.5">
      <MerchantLogo name={item.counterparty || '·'} size={36} letter />
      <span className="min-w-0 flex-1">
        <span translate="no" className="block truncate text-[0.94rem] font-medium text-ink">{item.counterparty || t(`ws.ob.${item.kind}`)}</span>
        <span className="block truncate text-[0.8rem] text-quiet">
          {[
            t(`ws.ob.${item.kind}`),
            item.monthly ? t('ws.loan.monthly', { amount: money(item.monthly, lang) }) : '',
            item.months_left ? t('ws.loan.left', { count: item.months_left }) : '',
            item.due ? t('ws.loan.due', { date: shortDate(item.due, lang) }) : '',
          ]
            .filter(Boolean)
            .join(' · ')}
        </span>
      </span>
      <span className={cn('figure shrink-0 text-[0.96rem] font-semibold', mine ? 'text-profit' : 'text-ink')}>{money(item.amount, lang)}</span>
    </li>
  )
}

export default function Loans() {
  const { t } = useTranslation()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const loans = workspace.offers.filter((offer) => offer.kind === 'loan').sort((a, b) => a.rate - b.rate)
  const open = workspace.obligations.filter((item) => item.status !== 'closed')
  const related = workspace.proposals.filter((proposal) => proposal.action.type === 'loan_application' || proposal.action.type === 'schedule_payment')

  return (
    <>
      <ViewHead icon={<HandCoins strokeWidth={1.75} />} kicker={t('ws.view.loans')} title={t('ws.loan.title')} lead={t('ws.loan.lead')} />
      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-2">
        <div className="space-y-4">
          {workspace.debt && <Load debt={workspace.debt} />}
          {workspace.score && <Score score={workspace.score} />}
        </div>
        <div className="space-y-4">
          <Card title={t('ws.loan.obligations')}>
            {open.length ? (
              <ul className="divide-y divide-line/70">
                {open.map((item) => (
                  <ObligationRow key={item.id} item={item} />
                ))}
              </ul>
            ) : (
              <Empty>{t('ws.loan.obligations.none')}</Empty>
            )}
          </Card>
          {related.length > 0 && (
            <Card title={t('ws.over.proposals')}>
              <ul className="space-y-2">
                {related.map((proposal) => (
                  <li key={proposal.id}>
                    <ProposalRow proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} />
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
      <div className="mt-4">
        <Card title={t('ws.loan.offers')}>
          {loans.length ? (
            <Few items={loans} first={3} className="space-y-2">
              {(offer, index) => <OfferRow key={offer.id} offer={offer} best={index === 0} />}
            </Few>
          ) : (
            <Empty>{t('ws.loan.offers.none')}</Empty>
          )}
        </Card>
      </div>
    </>
  )
}
