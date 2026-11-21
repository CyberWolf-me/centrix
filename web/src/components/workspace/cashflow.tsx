// Cash flow for a running business: the balance day by day for the next 30 days, with the days
// it runs short marked, and the proposals that close the gaps.

import { LineChart, TriangleAlert } from 'lucide-react'
import { useId } from 'react'
import { useTranslation } from 'react-i18next'
import { money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { ActionType, Cashflow } from '@/lib/money'
import { shortDate, useWorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, ProposalRow, Stat, ViewHead } from './parts'

const RELATED: ActionType[] = ['schedule_payment', 'send_reminder', 'set_setaside', 'open_pot']
const W = 720
const H = 220
const PAD = 14

/** The balance as a line over the days; below zero is drawn in the loss colour. */
function Chart({ flow }: { flow: Cashflow }) {
  const { t } = useTranslation()
  const lang = useLang()
  const clip = useId()
  const days = flow.days
  const values = days.map((day) => day.balance)
  const top = Math.max(...values, 0)
  const bottom = Math.min(...values, 0)
  const span = top - bottom || 1
  const x = (index: number) => PAD + (index / Math.max(1, days.length - 1)) * (W - PAD * 2)
  const y = (value: number) => PAD + ((top - value) / span) * (H - PAD * 2)
  const line = days.map((day, index) => `${index ? 'L' : 'M'}${x(index).toFixed(1)},${y(day.balance).toFixed(1)}`).join(' ')
  const area = `${line} L${x(days.length - 1).toFixed(1)},${y(0).toFixed(1)} L${x(0).toFixed(1)},${y(0).toFixed(1)} Z`
  const gaps = new Set(flow.gaps.map((gap) => gap.date))
  const first = days[0]
  const last = days[days.length - 1]
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t('ws.cash.balance')}>
        <defs>
          <clipPath id={`${clip}-up`}>
            <rect x="0" y="0" width={W} height={y(0)} />
          </clipPath>
          <clipPath id={`${clip}-down`}>
            <rect x="0" y={y(0)} width={W} height={H - y(0)} />
          </clipPath>
        </defs>
        <path d={area} fill="var(--brand)" opacity="0.28" clipPath={`url(#${clip}-up)`} />
        <path d={area} fill="var(--color-loss)" opacity="0.16" clipPath={`url(#${clip}-down)`} />
        <line x1={PAD} x2={W - PAD} y1={y(0)} y2={y(0)} stroke="var(--color-line)" strokeDasharray="4 4" />
        <path d={line} fill="none" stroke="var(--color-ink)" strokeWidth="2.25" strokeLinejoin="round" strokeLinecap="round" clipPath={`url(#${clip}-up)`} />
        <path d={line} fill="none" stroke="var(--color-loss)" strokeWidth="2.25" strokeLinejoin="round" strokeLinecap="round" clipPath={`url(#${clip}-down)`} />
        {days.map((day, index) =>
          gaps.has(day.date) ? <circle key={day.date} cx={x(index)} cy={y(day.balance)} r="5" fill="var(--color-loss)" stroke="#fff" strokeWidth="2" /> : null,
        )}
      </svg>
      <figcaption className="mt-1 flex justify-between text-[0.8rem] text-quiet">
        <span>{shortDate(first.date, lang)}</span>
        <span>{shortDate(last.date, lang)}</span>
      </figcaption>
    </figure>
  )
}

export default function CashflowView() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const flow = workspace.cashflow
  const related = workspace.proposals.filter((proposal) => RELATED.includes(proposal.action.type))
  const days = flow?.days ?? []
  const lowest = days.length ? days.reduce((low, day) => (day.balance < low.balance ? day : low), days[0]) : null

  return (
    <>
      <ViewHead icon={<LineChart strokeWidth={1.75} />} kicker={t('ws.view.cashflow')} title={t('ws.cash.title')} lead={t('ws.cash.lead')} />
      {!flow || days.length < 2 ? (
        <Empty>{t('ws.cash.none')}</Empty>
      ) : (
        <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
          <Card>
            <div className="mb-5 grid gap-5 sm:grid-cols-3">
              <Stat label={t('ws.cash.today')} value={days[0].balance} />
              <Stat label={t('ws.cash.lowest')} value={lowest?.balance ?? null} note={lowest ? shortDate(lowest.date, lang) : undefined} />
              <Stat label={t('ws.cash.end')} value={days[days.length - 1].balance} />
            </div>
            <Chart flow={flow} />
          </Card>
          <div className="space-y-4">
            <Card title={t('ws.cash.gaps')}>
              {flow.gaps.length ? (
                <ul className="space-y-2">
                  {flow.gaps.map((gap) => (
                    <li key={gap.date} className="flex gap-2.5 rounded-[14px] bg-loss-wash px-3.5 py-3 text-[0.92rem] text-ink">
                      <TriangleAlert className="mt-0.5 size-4 shrink-0 text-loss" aria-hidden="true" />
                      <span>
                        <span className="font-semibold">{t('ws.cash.gap', { date: shortDate(gap.date, lang), amount: money(gap.short_by, lang) })}</span>
                        {gap.cause && <span className="block text-[0.84rem] text-quiet">{gap.cause}</span>}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>{t('ws.cash.gaps.none')}</Empty>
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
      )}
    </>
  )
}
