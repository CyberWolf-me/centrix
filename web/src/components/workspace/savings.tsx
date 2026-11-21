// Savings: the money sitting unused on the card, the deposits found for it, other places for
// money (a government bill, gold, shares, a share in businesses, crypto) and what is already open
// in the practice bank.

import { PiggyBank } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { MerchantLogo } from '@/components/brand/merchant'
import { InvestList } from '@/components/canvas/invest'
import { money } from '@/lib/format'
import { fullDate } from '@/lib/money-text'
import { useLang } from '@/lib/i18n'
import type { ActionType } from '@/lib/money'
import { useWorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, Few, OfferRow, ProposalRow, Stat, ViewHead } from './parts'

const RELATED: ActionType[] = ['open_deposit', 'set_sweep', 'open_pot', 'transfer']

export default function Savings() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const idle = workspace.idle
  const deposits = workspace.offers.filter((offer) => offer.kind === 'deposit').sort((a, b) => b.rate - a.rate)
  const mine = workspace.accounts.filter((account) => account.kind !== 'card' && account.status !== 'closed')
  const investments = workspace.investments ?? []
  const related = workspace.proposals.filter((proposal) => RELATED.includes(proposal.action.type))

  return (
    <>
      <ViewHead icon={<PiggyBank strokeWidth={1.75} />} kicker={t('ws.view.savings')} title={t('ws.save.title')} lead={t('ws.save.lead')} />
      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div className="space-y-4">
          <Card tone={idle && idle.idle > 0 ? 'wash' : 'paper'}>
            <Stat
              label={t('ws.save.idle')}
              value={idle?.idle ?? null}
              note={idle ? (idle.idle > 0 ? t('ws.tile.idle.note', { days: idle.days }) : t('ws.tile.idle.none')) : undefined}
            />
            {idle && (
              <dl className="mt-5 space-y-2 border-t border-ink/10 pt-4 text-[0.9rem]">
                <div className="flex justify-between gap-4">
                  <dt className="text-quiet">{t('ws.save.idle.min', { days: idle.days })}</dt>
                  <dd className="figure font-medium text-ink">{money(idle.min_balance, lang)}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-quiet">{t('ws.save.idle.cushion')}</dt>
                  <dd className="figure font-medium text-ink">{money(idle.cushion, lang)}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="font-medium text-ink">{t('ws.save.idle.free')}</dt>
                  <dd className="figure font-semibold text-ink">{money(idle.idle, lang)}</dd>
                </div>
              </dl>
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
          {mine.length > 0 && (
            <Card title={t('ws.save.mine')}>
              <ul className="space-y-2">
                {mine.map((account) => (
                  <li key={account.id} className="flex items-center gap-3 rounded-[14px] border border-line bg-cloud px-3.5 py-3">
                    <MerchantLogo name={account.bank} size={36} letter />
                    <span className="min-w-0 flex-1">
                      <span translate={account.name ? 'no' : undefined} className="block truncate text-[0.94rem] font-semibold text-ink">{account.name || t(`ws.account.${account.kind}`)}</span>
                      <span className="block truncate text-[0.8rem] text-quiet">{account.bank}</span>
                    </span>
                    <span className="figure shrink-0 font-semibold text-ink">{money(account.balance, lang)}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>

        <div className="space-y-4">
          <Card title={t('ws.save.offers')}>
            {deposits.length ? (
              <Few items={deposits} className="space-y-2">
                {(offer, index) => <OfferRow key={offer.id} offer={offer} best={index === 0} />}
              </Few>
            ) : (
              <Empty>{t('ws.save.offers.none')}</Empty>
            )}
          </Card>
          {investments.length > 0 && (
            <Card title={t('money.invest.title')}>
              <InvestList options={investments} roomy className="space-y-2" />
              <p className="mt-3 text-[0.8rem] leading-snug text-quiet">{t('ws.save.invest.note', { date: fullDate(investments[0].as_of ?? '') })}</p>
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
