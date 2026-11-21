// Places for money besides a deposit (a government bill, gold bars, shares, a share in
// businesses, crypto), each as its own page describes it. A yearly figure is shown only where the
// page publishes one; the chip says, in the page's words, what the money risks.

import { motion, useReducedMotion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { ArrowUpRight, Bitcoin, ChartCandlestick, Coins, Landmark, Store, type LucideIcon } from 'lucide-react'
import type { InvestOption } from '@/lib/events'
import { money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { pct } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import { host } from './model'

const ICON: Record<InvestOption['kind'], LucideIcon> = {
  bond: Landmark,
  gold: Coins,
  shares: ChartCandlestick,
  business: Store,
  crypto: Bitcoin,
}

const TONE: Record<InvestOption['tone'], { chip: string; dot: string }> = {
  low: { chip: 'bg-profit-wash text-profit', dot: 'bg-profit' },
  medium: { chip: 'bg-amber-wash text-amber-ink', dot: 'bg-amber' },
  high: { chip: 'bg-rose-wash text-rose-ink', dot: 'bg-rose' },
}

export function InvestList({
  options,
  freshKey = null,
  roomy = false,
  className,
}: {
  options: InvestOption[]
  /** The option that has just landed (the review screen points at it). */
  freshKey?: string | null
  /** With room to spare: larger type and each option's note. */
  roomy?: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const still = useReducedMotion() ?? false
  return (
    <ul className={className}>
      {options.map((option) => {
        const Icon = ICON[option.kind]
        const tone = TONE[option.tone]
        const fresh = option.key === freshKey
        const domain = host(option.url)
        return (
          <motion.li
            key={option.key}
            data-invest={option.key}
            data-anchor={fresh ? 'invest-fresh' : undefined}
            initial={still ? false : { opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
            className={cn(
              'flex items-start transition-colors duration-700',
              // On a phone the figure and the source go under the words.
              roomy ? 'flex-wrap gap-x-3 gap-y-2 rounded-[14px] border border-line bg-cloud px-3.5 py-3 sm:flex-nowrap' : 'gap-2.5 border-b border-line/70 px-3.5 py-2',
              fresh && 'bg-violet-wash/60',
            )}
          >
            <span
              aria-hidden="true"
              className={cn('grid shrink-0 place-items-center rounded-[30%] bg-white text-ink ring-1 ring-line ring-inset', roomy ? 'size-9' : 'size-7')}
            >
              <Icon className={roomy ? 'size-[18px]' : 'size-3.5'} strokeWidth={1.9} />
            </span>
            <div className="min-w-0 flex-1">
              <p className={cn('leading-tight text-quiet', roomy ? 'text-[0.94rem]' : 'truncate text-[0.82rem]')}>
                <span className="font-semibold text-ink">{option.name}</span> · {option.provider}
              </p>
              <p className={cn('mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 leading-tight text-quiet', roomy ? 'text-[0.78rem]' : 'text-[0.68rem]')}>
                <span className={cn('inline-flex items-center gap-1 rounded-full px-1.5 py-[2px] leading-none font-medium whitespace-nowrap', roomy ? 'text-[0.72rem]' : 'text-[0.64rem]', tone.chip)}>
                  <span className={cn('size-1.5 shrink-0 rounded-full', tone.dot)} />
                  {option.chip}
                </span>
                <span>{option.tax}</span>
              </p>
              {roomy && <p className="mt-1.5 text-[0.82rem] leading-snug text-quiet">{option.note}</p>}
            </div>
            <div className={cn('shrink-0 text-right', roomy && 'flex w-full items-baseline justify-between gap-3 pl-12 text-left sm:block sm:w-auto sm:pl-0 sm:text-right')}>
              {option.rate !== null ? (
                <p className="leading-none">
                  <span className={cn('figure font-semibold text-ink', roomy ? 'text-[1.15rem]' : 'text-[1rem]')}>{pct(option.rate)}</span>
                  <span className="num ml-1 text-[0.66rem] text-quiet">{t('money.invest.year')}</span>
                </p>
              ) : option.price !== null ? (
                <p className="leading-none">
                  <span className={cn('figure font-semibold text-ink', roomy ? 'text-[0.94rem]' : 'text-[0.82rem]')}>{money(option.price, lang)}</span>
                  {option.price_grams !== null && <span className="num ml-1 text-[0.66rem] text-quiet">{t('money.invest.grams', { n: option.price_grams })}</span>}
                </p>
              ) : null}
              {domain && (
                <a
                  href={option.url}
                  target="_blank"
                  rel="noreferrer"
                  aria-label={t('money.offers.open', { site: domain })}
                  className={cn('mono inline-flex max-w-[9rem] items-center gap-0.5 text-[0.68rem] leading-tight text-sky hover:underline', (option.rate !== null || option.price !== null) && (roomy ? 'sm:mt-1.5' : 'mt-1.5'))}
                >
                  <span className="truncate">{domain}</span>
                  <ArrowUpRight className="size-3 shrink-0" aria-hidden="true" />
                </a>
              )}
            </div>
          </motion.li>
        )
      })}
    </ul>
  )
}
