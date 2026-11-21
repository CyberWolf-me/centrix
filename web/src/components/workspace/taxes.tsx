// Taxes. For a person: what the statement shows is owed or can come back, with the base, the
// amount, the date and the rule's source. For a business: the tax on its receipts, the social
// tax, and the regimes side by side. Beside both: the proposals that deal with it.

import { BadgeCheck, ReceiptText, TriangleAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Notice } from '@/components/app/parts'
import { money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { ActionType } from '@/lib/money'
import { cn } from '@/lib/utils'
import { shortDate, useWorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, ProposalRow, ViewHead } from './parts'

const RELATED: ActionType[] = ['prepare_declaration', 'set_setaside']

type Rule = { label?: string; source?: string; verified?: boolean; value?: number | string; unit?: string | null }

type Finding = {
  kind: string
  title?: string
  amount_base: number
  tax: number
  due?: string | null
  pay_by?: string | null
  months?: number
  rule?: Rule | string
}

type Personal = {
  kind: 'personal'
  year?: number
  findings: Finding[]
  salary_withheld?: { months: number; net: number; tax: number; rule?: Rule }
}

type Line = { key: string; label: string; amount: number | null; verified?: boolean; extra?: boolean }
type Regime = { regime: string; label: string; available: boolean; reason?: string | null; lines: Line[]; total: number; left: number; complete: boolean; verified?: boolean }

type Business = {
  kind: 'business'
  regime: string
  regime_label: string
  period?: { from: string; to: string }
  turnover: { base: number; rate: number; tax: number; verified?: boolean; rule?: Rule }
  turnover_monthly: { base: number; tax: number }
  social_monthly?: { amount: number; rule?: Rule }
  compare?: { rows: Regime[] }
}

function ruleOf(rule: Rule | string | undefined): Rule | null {
  return rule && typeof rule === 'object' ? rule : null
}

function Source({ rule }: { rule: Rule | null }) {
  const { t } = useTranslation()
  if (!rule?.source) return null
  return (
    <a href={rule.source} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1.5 text-[0.8rem] font-medium text-ink underline decoration-ink/25 underline-offset-4 hover:decoration-ink">
      {rule.verified === false ? <TriangleAlert className="size-3.5 text-gold-ink" aria-hidden="true" /> : <BadgeCheck className="size-3.5 text-profit" aria-hidden="true" />}
      {rule.label ?? t('common.source')}
    </a>
  )
}

function FindingCard({ finding }: { finding: Finding }) {
  const { t } = useTranslation()
  const lang = useLang()
  const refund = finding.kind.includes('refund')
  return (
    <li className={cn('rounded-[16px] border p-4 sm:p-5', refund ? 'border-profit/30 bg-profit-wash' : 'border-rose/25 bg-rose-wash')}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="min-w-0 flex-1 basis-56 text-[1rem] leading-snug font-semibold text-ink">{finding.title ?? t(`money.tax.kind.${finding.kind}`, { defaultValue: finding.kind })}</p>
        {finding.due && <span className="shrink-0 rounded-full bg-white px-2.5 py-0.5 text-[0.78rem] font-semibold text-ink">{t('ws.tax.due', { date: shortDate(finding.due, lang, true) })}</span>}
      </div>
      <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-2">
        <div>
          <dt className="text-[0.76rem] text-quiet">{t('ws.tax.base')}</dt>
          <dd className="figure text-[1.05rem] font-medium text-ink">{money(finding.amount_base, lang)}</dd>
        </div>
        <div>
          <dt className="text-[0.76rem] text-quiet">{t(refund ? 'ws.tax.refund' : 'ws.tax.amount')}</dt>
          <dd className={cn('figure text-[1.25rem] font-semibold', refund ? 'text-profit' : 'text-rose-ink')}>{money(finding.tax, lang)}</dd>
        </div>
        {finding.pay_by && (
          <div>
            <dt className="text-[0.76rem] text-quiet">{t('ws.tax.pay_by')}</dt>
            <dd className="text-[0.95rem] font-medium text-ink">{shortDate(finding.pay_by, lang, true)}</dd>
          </div>
        )}
      </dl>
      <Source rule={ruleOf(finding.rule)} />
    </li>
  )
}

function PersonalTaxes({ tax }: { tax: Personal }) {
  const { t } = useTranslation()
  const lang = useLang()
  const withheld = tax.salary_withheld
  return (
    <>
      {tax.findings.length ? (
        <ul className="space-y-3">
          {tax.findings.map((finding, index) => (
            <FindingCard key={`${finding.kind}-${index}`} finding={finding} />
          ))}
        </ul>
      ) : (
        <Empty>{t('ws.tax.none')}</Empty>
      )}
      {withheld && withheld.tax > 0 && (
        <div className="mt-3 rounded-[16px] border border-line bg-white p-4 sm:p-5">
          <p className="text-[0.95rem] font-semibold text-ink">{t('ws.tax.withheld.title')}</p>
          <p className="mt-1 text-[0.86rem] leading-relaxed text-quiet">{t('ws.tax.withheld.note', { months: withheld.months })}</p>
          <p className="figure mt-2 text-[1.25rem] font-semibold text-ink">{money(withheld.tax, lang)}</p>
          <Source rule={ruleOf(withheld.rule)} />
        </div>
      )}
    </>
  )
}

function BusinessTaxes({ tax }: { tax: Business }) {
  const { t } = useTranslation()
  const lang = useLang()
  const rows = tax.compare?.rows ?? []
  const social = tax.social_monthly?.amount ?? 0
  return (
    <>
      <div className="rounded-[18px] bg-ink p-5 text-white sm:p-6">
        <p className="text-[0.74rem] font-semibold tracking-[0.12em] text-white/60 uppercase">{t('ws.tax.biz.regime')}</p>
        <p className="mt-1 font-display text-[1.35rem] font-semibold">{tax.regime_label}</p>
        <dl className="mt-4 grid gap-x-8 gap-y-4 sm:grid-cols-3">
          <div>
            <dt className="text-[0.78rem] text-white/60">{t('ws.tax.biz.receipts')}</dt>
            <dd className="figure mt-0.5 text-[1.15rem] font-medium">{money(tax.turnover_monthly.base, lang)}</dd>
          </div>
          <div>
            <dt className="text-[0.78rem] text-white/60">{t('ws.tax.biz.turnover', { rate: tax.turnover.rate })}</dt>
            <dd className="figure mt-0.5 text-[1.15rem] font-medium text-brand">{money(tax.turnover_monthly.tax, lang)}</dd>
          </div>
          {social > 0 && (
            <div>
              <dt className="text-[0.78rem] text-white/60">{t('ws.tax.biz.social')}</dt>
              <dd className="figure mt-0.5 text-[1.15rem] font-medium text-brand">{money(social, lang)}</dd>
            </div>
          )}
        </dl>
        {tax.period && (
          <p className="mt-4 text-[0.82rem] text-white/60">
            {t('ws.tax.biz.period', { from: shortDate(tax.period.from, lang), to: shortDate(tax.period.to, lang, true), base: money(tax.turnover.base, lang), tax: money(tax.turnover.tax, lang) })}
          </p>
        )}
      </div>
      {tax.turnover.verified === false && (
        <Notice level="warning" className="mt-3">
          {t('ws.tax.biz.unverified')}
        </Notice>
      )}
      {rows.length > 0 && (
        <Card title={t('ws.tax.biz.compare')} className="mt-4">
          <p className="-mt-1 mb-3 text-[0.84rem] text-quiet">{t('ws.tax.biz.compare.note')}</p>
          <ul className="grid gap-3 @2xl:grid-cols-3">
            {rows.map((row) => (
              <li key={row.regime} className={cn('rounded-[14px] border p-4', row.regime === tax.regime ? 'border-brand-strong bg-brand-wash' : 'border-line bg-white', !row.available && 'opacity-60')}>
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[0.95rem] font-semibold text-ink">{row.label}</p>
                  {row.regime === tax.regime && <span className="rounded-full bg-brand px-2 py-0.5 text-[0.7rem] font-semibold text-brand-ink">{t('ws.tax.biz.yours')}</span>}
                </div>
                <p className="figure mt-2 text-[1.3rem] font-semibold text-ink">{money(row.total, lang)}</p>
                <p className="text-[0.76rem] text-quiet">{t(row.complete ? 'ws.tax.biz.year' : 'ws.tax.biz.year.partial')}</p>
                <ul className="mt-3 space-y-2 border-t border-line pt-3">
                  {row.lines.map((line) => (
                    <li key={line.key} className="text-[0.8rem]">
                      <span className="block leading-snug text-quiet">{line.label}</span>
                      <span className="figure block font-medium text-ink">{line.amount === null ? t('ws.tax.biz.line.unknown') : money(line.amount, lang)}</span>
                    </li>
                  ))}
                </ul>
                {!row.available && <p className="mt-2 text-[0.76rem] font-medium text-rose-ink">{t(`ws.tax.biz.reason.${row.reason ?? 'other'}`, { defaultValue: t('ws.tax.biz.reason.other') })}</p>}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  )
}

export default function Taxes() {
  const { t } = useTranslation()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const tax = workspace.tax as unknown as Personal | Business | Finding[] | null
  const related = workspace.proposals.filter((proposal) => RELATED.includes(proposal.action.type))
  const personal: Personal | null = Array.isArray(tax) ? { kind: 'personal', findings: tax } : tax && tax.kind === 'personal' ? tax : null
  const business = !Array.isArray(tax) && tax && tax.kind === 'business' && 'turnover' in tax ? tax : null

  return (
    <>
      <ViewHead icon={<ReceiptText strokeWidth={1.75} />} kicker={t('ws.view.taxes')} title={t('ws.tax.title')} lead={t(business ? 'ws.tax.biz.lead' : 'ws.tax.lead')} />
      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          {business ? <BusinessTaxes tax={business} /> : personal ? <PersonalTaxes tax={personal} /> : <Empty>{t('ws.tax.none')}</Empty>}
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
