import { ChevronDown, CircleCheck, CircleHelp, CircleX, Landmark } from 'lucide-react'
import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { SourceLink } from '@/components/app/parts'
import { rate } from '@/components/taxes/dates'
import type { LoanProduct } from '@/lib/api'
import { MerchantLogo } from '@/components/brand/merchant'
import { compact, compactParts, tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'

type Fit = 'ok' | 'unknown' | 'fail'

function fitOf(p: LoanProduct): Fit {
  if (!p.eligible) return 'fail'
  return p.checks.some((c) => c.status === 'unknown') ? 'unknown' : 'ok'
}

const ORDER: Record<Fit, number> = { ok: 0, unknown: 1, fail: 2 }

function Status({ product }: { product: LoanProduct }) {
  const { t } = useTranslation()
  const fit = fitOf(product)
  const names = (status: 'fail' | 'unknown', prefix: string) =>
    product.checks
      .filter((c) => c.status === status)
      .map((c) => t(`${prefix}.${c.code}`))
      .join(', ')
  const text =
    fit === 'fail'
      ? t('loan.fail', { items: names('fail', 'check') })
      : fit === 'unknown'
        ? t('loan.ok_unknown', { items: names('unknown', 'checkname') })
        : t('loan.ok')
  // "mos kelishi mumkin; bank e'lon qilmagan: …" reads best as a verdict and its detail.
  const at = text.search(/[;:]/)
  const head = at > 0 ? text.slice(0, at) : text
  const rest = at > 0 ? text.slice(at + 1).trim() : ''
  const look = {
    ok: { icon: CircleCheck, mark: 'text-profit' },
    unknown: { icon: CircleHelp, mark: 'text-gold-ink' },
    fail: { icon: CircleX, mark: 'text-loss' },
  }[fit]
  const Icon = look.icon
  return (
    <div className="flex gap-2.5">
      <Icon className={cn('mt-0.5 size-[1.1rem] shrink-0', look.mark)} aria-hidden="true" />
      <div className="text-[0.92rem] leading-snug">
        <p className="font-medium text-ink">{head[0].toLocaleUpperCase() + head.slice(1)}</p>
        {rest && <p className="mt-0.5 text-[0.85rem] text-quiet">{rest[0].toLocaleUpperCase() + rest.slice(1)}</p>}
      </div>
    </div>
  )
}

/** A rate range on one shared line, with a tick where the owner's own rate sits. */
function RateRange({ product, scale, yours }: { product: LoanProduct; scale: number; yours: number }) {
  const { t } = useTranslation()
  const low = product.rate_min
  const high = product.rate_max
  const label =
    low === null
      ? t('loanpage.rate.unknown')
      : high === null
        ? t('loanpage.rate.from', { rate: rate(low) })
        : high === low
          ? rate(low)
          : `${rate(low)} – ${rate(high)}`
  const at = (v: number) => `${Math.min(100, (v / scale) * 100)}%`
  return (
    <div>
      <p className="num text-[0.98rem] font-medium text-ink">{label}</p>
      {low !== null && (
        <div className="relative mt-2 h-2.5 w-full max-w-48" aria-hidden="true">
          <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line" />
          <div className="absolute top-1/2 h-3 w-px -translate-y-1/2 bg-ink/45" style={{ left: at(yours) }} />
          {high !== null && high > low ? (
            <div
              className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-brand"
              style={{ left: at(low), width: `calc(${at(high)} - ${at(low)})` }}
            />
          ) : (
            <div
              className={cn(
                'absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-white',
                high === null ? 'bg-brand/50' : 'bg-brand',
              )}
              style={{ left: at(low) }}
            />
          )}
        </div>
      )}
    </div>
  )
}

function Payment({ product }: { product: LoanProduct }) {
  const lang = useLang()
  const low = product.payment_at_rate_min
  const high = product.payment_at_rate_max
  if (low === null) return <span className="text-quiet">—</span>
  if (high === null || Math.abs(high - low) < 1000) {
    return <span className="num text-[0.98rem] text-ink">{compact(low, lang)}</span>
  }
  const a = compactParts(low, lang)
  const b = compactParts(high, lang)
  return (
    <span className="num text-[0.98rem] text-ink">
      {a.unit === b.unit ? `${a.text} – ${b.text} ${b.unit}` : `${compact(low, lang)} – ${compact(high, lang)}`}
    </span>
  )
}

const COLS = 'lg:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)_minmax(0,0.95fr)_minmax(0,1.35fr)]'

function ProductRow({ product, scale, yours }: { product: LoanProduct; scale: number; yours: number }) {
  const { t } = useTranslation()
  const fail = !product.eligible
  return (
    <li className={cn('grid gap-x-8 gap-y-4 border-b border-line py-5 last:border-b-0 lg:items-start', COLS)}>
      <div className={cn(fail && 'opacity-75')}>
        <p className="flex items-center gap-2.5 font-heading text-[1.02rem] font-semibold leading-snug text-ink">
          <MerchantLogo name={product.bank} size={28} />
          {tidy(product.bank)}
        </p>
        <p translate="no" className="mt-0.5 text-[0.92rem] text-quiet">{tidy(product.product)}</p>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[0.85rem]">
          {product.state_programme && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-wash px-2.5 py-0.5 font-medium text-ink">
              <Landmark className="size-3.5 text-brand" aria-hidden="true" />
              {t('loanpage.state')}
            </span>
          )}
          {product.source_url && <SourceLink href={product.source_url}>{t('loanpage.source')}</SourceLink>}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-6 lg:contents">
        <div className={cn(fail && 'opacity-75')}>
          <p className="mb-1 text-[0.8rem] text-quiet lg:hidden">{t('loan.product_rate')}</p>
          <RateRange product={product} scale={scale} yours={yours} />
        </div>
        <div className={cn(fail && 'opacity-75')}>
          <p className="mb-1 text-[0.8rem] text-quiet lg:hidden">{t('loan.product_payment')}</p>
          <Payment product={product} />
        </div>
      </div>
      <Status product={product} />
    </li>
  )
}

/**
 * The banks' products for this loan: those that may fit first, the rest behind a toggle.
 * `title`, `hint` and `yoursLabel` replace the loan wording, e.g. for the banks that would lend a funding gap.
 */
export function ProductList({
  products,
  yours,
  checked,
  title,
  hint,
  yoursLabel,
}: {
  products: LoanProduct[]
  yours: number
  checked: string
  title?: string
  hint?: string
  yoursLabel?: string
}) {
  const { t } = useTranslation()
  const listId = useId()
  const [showAll, setShowAll] = useState(false)

  const sorted = [...products].sort(
    (a, b) =>
      ORDER[fitOf(a)] - ORDER[fitOf(b)] || (a.rate_min ?? Infinity) - (b.rate_min ?? Infinity),
  )
  const fitting = sorted.filter((p) => p.eligible)
  const others = sorted.filter((p) => !p.eligible)
  const top = Math.max(yours, ...products.flatMap((p) => [p.rate_min ?? 0, p.rate_max ?? 0]))
  const scale = Math.max(0.2, Math.ceil((top * 1.08) / 0.1) * 0.1)

  return (
    <section className="rounded-[20px] border border-line bg-white">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3 px-6 pt-6 sm:px-8 sm:pt-8">
        <div>
          <h2 className="text-[clamp(1.25rem,2vw,1.55rem)] font-semibold text-ink">{title ?? t('loan.products')}</h2>
          <p className="mt-1 text-[0.92rem] text-quiet">{hint ?? t('loanpage.products.hint')}</p>
        </div>
        <p className="num text-[0.95rem] font-medium text-ink">
          {t('loanpage.products.count', { n: fitting.length })}
        </p>
      </div>

      <div className="px-6 sm:px-8">
        <p className="mt-4 flex items-center gap-1.5 text-[0.82rem] text-quiet">
          <span className="inline-block h-3 w-px bg-ink/45" aria-hidden="true" />
          {yoursLabel ?? t('loanpage.yourRate', { rate: rate(yours) })}
        </p>
        <div
          className={cn(
            'mt-4 hidden gap-x-8 border-b border-line pb-3 text-[0.82rem] text-quiet lg:grid',
            COLS,
          )}
          aria-hidden="true"
        >
          <span>{t('loan.bank')}</span>
          <span>{t('loan.product_rate')}</span>
          <span>{t('loan.product_payment')}</span>
          <span>{t('loan.status')}</span>
        </div>


        <ul>
          {fitting.map((p) => (
            <ProductRow key={p.product_id} product={p} scale={scale} yours={yours} />
          ))}
        </ul>

        {others.length > 0 && (
          <div className="border-t border-line">
            <button
              type="button"
              aria-expanded={showAll}
              aria-controls={listId}
              onClick={() => setShowAll((v) => !v)}
              className="my-3 inline-flex items-center gap-2 rounded-lg px-1 py-2 text-[0.92rem] font-medium text-brand transition-colors hover:text-ink"
            >
              <ChevronDown
                className={cn('size-4 transition-transform duration-300', showAll && 'rotate-180')}
                aria-hidden="true"
              />
              {showAll ? t('loanpage.less') : t('loanpage.more', { n: others.length })}
            </button>
            <ul id={listId} hidden={!showAll} className="border-t border-line">
              {others.map((p) => (
                <ProductRow key={p.product_id} product={p} scale={scale} yours={yours} />
              ))}
            </ul>
          </div>
        )}
      </div>

      <p className="rounded-b-[1.75rem] border-t border-line bg-frost/60 px-6 py-4 text-[0.85rem] leading-relaxed text-quiet sm:px-8">
        {t('loan.indicative', { date: checked })}
      </p>
    </section>
  )
}
