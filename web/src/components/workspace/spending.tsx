// Where the money goes: the month by category, the regular payments, and every payment with a
// search box. Also exports the list of payments for the Ledger view.

import { useInfiniteQuery } from '@tanstack/react-query'
import { ArrowLeftRight, Mic, Repeat, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { money } from '@/lib/format'
import { MerchantLogo } from '@/components/brand/merchant'
import { useLang } from '@/lib/i18n'
import { moneyApi, type ActionType, type Recurring, type Txn } from '@/lib/money'
import { cn } from '@/lib/utils'
import { categoryName, shortDate, useWorkspaceData, type WorkspaceData } from '@/lib/workspace'
import { CategoryBadge } from './kit'
import { viewPath } from './nav'
import { Card, Empty, ProposalRow, ShareBar, ViewHead } from './parts'

const SWATCHES = ['bg-ink', 'bg-violet', 'bg-teal', 'bg-brand', 'bg-rose', 'bg-gold', 'bg-quiet']
const PAGE = 10
// What Centrix suggests about spending: subscriptions to drop, a cashback card.
const RELATED: ActionType[] = ['cancel_subscription', 'order_card']

function TxnRow({ txn, workspace }: { txn: Txn; workspace: WorkspaceData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const incoming = txn.direction === 'in'
  return (
    <li className="flex items-center gap-3 py-3">
      <MerchantLogo name={txn.counterparty || txn.note} size={40} fallback={<CategoryBadge category={txn.category} size={40} />} />
      <span className="min-w-0 flex-1">
        <span translate="no" className="block truncate text-[0.94rem] font-medium text-ink">{txn.counterparty || txn.note || categoryName(workspace, txn.category)}</span>
        <span className="flex flex-wrap items-center gap-x-2 text-[0.8rem] text-quiet">
          <span>{shortDate(txn.date, lang)}</span>
          <span aria-hidden="true">·</span>
          <span>{categoryName(workspace, txn.category)}</span>
          {txn.source === 'voice' && (
            <span className="inline-flex items-center gap-1 rounded-full bg-violet-wash px-1.5 py-px text-[0.72rem] font-medium text-violet-ink">
              <Mic className="size-3" aria-hidden="true" />
              {t('ws.txns.voice')}
            </span>
          )}
          {txn.needs_review && <span className="rounded-full bg-gold-wash px-1.5 py-px text-[0.72rem] font-medium text-gold-ink">{t('ws.txns.review')}</span>}
        </span>
      </span>
      <span className={cn('figure shrink-0 text-[0.96rem] font-semibold', incoming ? 'text-profit' : 'text-ink')}>
        {incoming ? '+' : '−'}
        {money(txn.amount, lang)}
      </span>
    </li>
  )
}

/** Every payment, newest first, with a search box and a category filter. */
export function Transactions({ workspace, title }: { workspace: WorkspaceData; title: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = String(workspace.id)
  const [text, setText] = useState('')
  const [category, setCategory] = useState('')
  const q = useDeferredValue(text.trim())
  const list = useInfiniteQuery({
    queryKey: ['transactions', id, lang, q, category],
    queryFn: ({ pageParam }) => moneyApi.transactions(id, lang, { limit: PAGE, offset: pageParam, q, category }),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const seen = pages.reduce((sum, page) => sum + page.items.length, 0)
      return seen < last.total && last.items.length > 0 ? seen : undefined
    },
  })
  const items = list.data?.pages.flatMap((page) => page.items) ?? []
  const total = list.data?.pages[0]?.total ?? 0
  const categories = workspace.categories ?? []

  return (
    <Card title={title} hint={total ? t('ws.txns.count', { shown: items.length, total }) : undefined}>
      <div className="flex flex-wrap gap-2">
        <label className="relative min-w-0 flex-1 basis-56">
          <span className="sr-only">{t('ws.txns.search')}</span>
          <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-quiet" aria-hidden="true" />
          <input
            type="search"
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={t('ws.txns.search')}
            className="h-10 w-full rounded-full border border-line bg-cloud pr-4 pl-10 text-[0.92rem] text-ink placeholder:text-quiet focus:border-ink/40 focus:outline-none"
          />
        </label>
        {categories.length > 0 && (
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            aria-label={t('ws.spend.categories')}
            className="h-10 max-w-full rounded-full border border-line bg-cloud px-4 text-[0.92rem] text-ink focus:border-ink/40 focus:outline-none"
          >
            <option value="">{t('ws.txns.all')}</option>
            {categories.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        )}
      </div>
      {items.length ? (
        <ul className="mt-3 divide-y divide-line/70">
          {items.map((txn) => (
            <TxnRow key={txn.id} txn={txn} workspace={workspace} />
          ))}
        </ul>
      ) : (
        !list.isLoading && <p className="mt-4 text-[0.92rem] text-quiet">{t('ws.txns.none')}</p>
      )}
      {list.hasNextPage && (
        <button
          type="button"
          onClick={() => void list.fetchNextPage()}
          disabled={list.isFetchingNextPage}
          className="mt-3 rounded-full border border-line px-4 py-2 text-[0.88rem] font-medium text-ink hover:border-ink/40 disabled:opacity-60"
        >
          {t('ws.txns.more')}
        </button>
      )}
    </Card>
  )
}

function RecurringRow({ series }: { series: Recurring }) {
  const { t } = useTranslation()
  const lang = useLang()
  return (
    <li className="flex items-center gap-3 py-2.5">
      <MerchantLogo
        name={series.counterparty}
        size={32}
        fallback={
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-violet-wash text-violet-ink" aria-hidden="true">
            <Repeat className="size-4" />
          </span>
        }
      />
      <span className="min-w-0 flex-1">
        <span translate="no" className="block truncate text-[0.94rem] font-medium text-ink">{series.counterparty}</span>
        <span className="block truncate text-[0.8rem] text-quiet">
          {[
            t(`ws.recurring.${series.kind}`, { defaultValue: series.kind }),
            t('ws.spend.recurring.times', { count: series.times }),
            series.next_date ? t('ws.spend.recurring.next', { date: shortDate(series.next_date, lang) }) : '',
          ]
            .filter(Boolean)
            .join(' · ')}
        </span>
      </span>
      <span className={cn('figure shrink-0 text-[0.96rem] font-semibold', series.direction === 'in' ? 'text-profit' : 'text-ink')}>{money(series.amount, lang)}</span>
    </li>
  )
}

export default function Spending() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const summary = workspace.summary
  const out = workspace.recurring.filter((series) => series.direction !== 'in')
  const related = workspace.proposals.filter((proposal) => RELATED.includes(proposal.action.type))
  const id = String(workspace.id)

  return (
    <>
      <ViewHead icon={<ArrowLeftRight strokeWidth={1.75} />} kicker={t('ws.view.spending')} title={t('ws.spend.title')} lead={t('ws.spend.lead')} />
      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-2">
        <Card title={t('ws.spend.categories')} hint={summary ? `${t('ws.tile.outflow')}: ${money(summary.outflow_monthly, lang)}` : undefined}>
          {summary?.by_category.length ? (
            <div className="space-y-3.5">
              {summary.by_category.slice(0, 10).map((row, index) => (
                <ShareBar
                  key={row.category}
                  label={categoryName(workspace, row.category)}
                  amount={money(row.monthly, lang)}
                  share={row.share}
                  swatch={SWATCHES[Math.min(index, SWATCHES.length - 1)]}
                />
              ))}
            </div>
          ) : (
            <Empty>{t('ws.txns.none')}</Empty>
          )}
        </Card>
        <Card title={t('ws.spend.recurring')}>
          {out.length ? (
            <ul className="divide-y divide-line/70">
              {out.map((series) => (
                <RecurringRow key={series.key} series={series} />
              ))}
            </ul>
          ) : (
            <Empty>{t('ws.spend.recurring.none')}</Empty>
          )}
        </Card>
      </div>
      {related.length > 0 && (
        <div className="mt-4">
          <Card title={t('ws.over.proposals')}>
            <ul className="grid grid-cols-1 gap-2 @3xl:grid-cols-2">
              {related.map((proposal) => (
                <li key={proposal.id}>
                  <ProposalRow proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} />
                </li>
              ))}
            </ul>
          </Card>
        </div>
      )}
      <div className="mt-4">
        <Transactions workspace={workspace} title={t('ws.txns.title')} />
      </div>
    </>
  )
}
