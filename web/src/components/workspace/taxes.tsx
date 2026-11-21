// Taxes: what the statement shows is owed or can come back, each with its base, the amount and
// the date, and the proposals that deal with it.

import { ReceiptText } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Notice } from '@/components/app/parts'
import { money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { ActionType, TaxDuty } from '@/lib/money'
import { cn } from '@/lib/utils'
import { shortDate, useWorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, ProposalRow, ViewHead } from './parts'

const RELATED: ActionType[] = ['prepare_declaration', 'set_setaside']

/** Findings come as `{kind, amount_base, tax, due}`; newer ones may add a label and a source. */
type Duty = TaxDuty & { label?: string; source?: string; kind: string }

function DutyCard({ duty }: { duty: Duty }) {
  const { t } = useTranslation()
  const lang = useLang()
  const refund = duty.kind.includes('refund')
  return (
    <li className={cn('rounded-[16px] border p-4 sm:p-5', refund ? 'border-profit/30 bg-profit-wash' : 'border-rose/25 bg-rose-wash')}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="min-w-0 flex-1 basis-56 text-[1rem] leading-snug font-semibold text-ink">{duty.label ?? t(`money.tax.kind.${duty.kind}`, { defaultValue: duty.kind })}</p>
        {duty.due && <span className="shrink-0 rounded-full bg-white px-2.5 py-0.5 text-[0.78rem] font-semibold text-ink">{t('ws.tax.due', { date: shortDate(duty.due, lang, true) })}</span>}
      </div>
      <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-2">
        <div>
          <dt className="text-[0.76rem] text-quiet">{t('ws.tax.base')}</dt>
          <dd className="figure text-[1.05rem] font-medium text-ink">{money(duty.amount_base, lang)}</dd>
        </div>
        <div>
          <dt className="text-[0.76rem] text-quiet">{t(refund ? 'ws.tax.refund' : 'ws.tax.amount')}</dt>
          <dd className={cn('figure text-[1.25rem] font-semibold', refund ? 'text-profit' : 'text-rose-ink')}>{money(duty.tax, lang)}</dd>
        </div>
      </dl>
      {duty.source && (
        <a href={duty.source} target="_blank" rel="noreferrer" className="mt-2 inline-block text-[0.8rem] font-medium text-ink underline decoration-ink/25 underline-offset-4 hover:decoration-ink">
          {t('common.source')}
        </a>
      )}
    </li>
  )
}

export default function Taxes() {
  const { t } = useTranslation()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const duties = (Array.isArray(workspace.tax) ? workspace.tax : []) as Duty[]
  const related = workspace.proposals.filter((proposal) => RELATED.includes(proposal.action.type))

  return (
    <>
      <ViewHead icon={<ReceiptText strokeWidth={1.75} />} kicker={t('ws.view.taxes')} title={t('ws.tax.title')} lead={t('ws.tax.lead')} />
      <div className="grid gap-4 @4xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <div>
          {duties.length ? (
            <ul className="space-y-3">
              {duties.map((duty, index) => (
                <DutyCard key={`${duty.kind}-${index}`} duty={duty} />
              ))}
            </ul>
          ) : (
            <Empty>{t('ws.tax.none')}</Empty>
          )}
          <Notice level="info" className="mt-4">
            {t('ws.tax.estimate')}
          </Notice>
        </div>
        {related.length > 0 && (
          <Card title={t('ws.tax.related')} className="self-start">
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
    </>
  )
}
