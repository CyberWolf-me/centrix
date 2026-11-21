// The offers window: what the banks' pages say, side by side. Each row is a rate Centrix read on
// a page (it flies in from the browser) or took from the products file, with the page and the
// day it was read. Under the banks: other places for money (a government bill, gold, shares, a
// share in businesses, crypto), each as its own page describes it.

import { useEffect, useRef } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { ArrowUpRight, Check, Landmark, Lock } from 'lucide-react'
import { Favicon } from '@/components/run/browser'
import type { InvestOption } from '@/lib/events'
import { number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { fullDate, productName, rate } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import { InvestList } from './invest'
import { bestFlexible, host, type OfferRow } from './model'
import { Empty, Window } from './window'

export function OffersWindow({
  offers,
  freshKey,
  investments = [],
  freshInvest = null,
  active,
  className,
}: {
  offers: OfferRow[]
  freshKey: string | null
  investments?: InvestOption[]
  freshInvest?: string | null
  active: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const still = useReducedMotion() ?? false
  const best = bestFlexible(offers)
  // The list scrolls to an option as it lands under the banks' rates.
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = freshInvest ? box.current?.querySelector<HTMLElement>(`[data-invest="${freshInvest}"]`) : null
    if (box.current && el) box.current.scrollTo({ top: el.offsetTop + el.offsetHeight - box.current.clientHeight + 6, behavior: still ? 'auto' : 'smooth' })
  }, [freshInvest, still])
  const head = 'border-b border-line px-2 py-2 text-left text-[0.68rem] font-medium whitespace-nowrap text-quiet first:pl-3.5 last:pr-3.5'
  const cell = 'border-b border-line/70 px-2 py-2 align-top first:pl-3.5 last:pr-3.5'
  return (
    <Window
      id="offers"
      title={t('money.win.offers')}
      icon={<Landmark className="size-4" aria-hidden="true" />}
      status={offers.length + investments.length ? <span className="num">{number(offers.length + investments.length)}</span> : null}
      active={active}
      className={className}
    >
      <div ref={box} className="@container relative flex h-full flex-col overflow-y-auto overscroll-contain [scrollbar-width:thin]">
        {/* A narrow window: one offer under another. */}
        <ul className="@[30rem]:hidden">
          {offers.map((offer) => {
            const domain = host(offer.url)
            return (
              <motion.li
                key={offer.id}
                initial={still ? false : { opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                className={cn('border-b border-line/70 px-3.5 py-2.5 transition-colors duration-700', offer.key === freshKey && 'bg-violet-wash/60')}
              >
                <div className="flex items-start gap-2">
                  <span className="flex h-[1.05rem] shrink-0 items-center">
                    <Favicon domain={domain || offer.bank} size={18} />
                  </span>
                  <p className="min-w-0 flex-1 text-[0.84rem] leading-tight text-quiet">
                    <span translate="no" className="font-semibold text-ink">{offer.bank}</span> · <span translate="no">{productName(offer, lang)}</span>
                  </p>
                  <span className="figure shrink-0 text-[1rem] leading-none font-semibold text-ink">{rate(offer.rate)}</span>
                </div>
                <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 pl-6 text-[0.74rem] leading-tight text-quiet">
                  <span className="num text-ink">
                    {offer.term_months ? t('money.offers.term.months', { n: offer.term_months }) : t('money.offers.term.none')}
                  </span>
                  <span className={cn('inline-flex items-center gap-1', offer.flexible && 'text-ink')}>
                    {offer.flexible ? (
                      <Check className="size-3.5 shrink-0 text-profit" strokeWidth={3} aria-hidden="true" />
                    ) : (
                      <Lock className="size-3 shrink-0" aria-hidden="true" />
                    )}
                    {t(offer.flexible ? 'money.offers.flexible.yes' : 'money.offers.flexible.no')}
                  </span>
                  {best?.id === offer.id && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-brand-wash px-1.5 py-[2px] text-[0.64rem] leading-none font-medium text-brand-ink">
                      <span className="size-1.5 shrink-0 rounded-full bg-brand-strong" />
                      {t('money.offers.best')}
                    </span>
                  )}
                </p>
                <p className="mt-1 flex items-center gap-2 pl-6 text-[0.68rem] leading-tight text-quiet">
                  {offer.source === 'web' && offer.url ? (
                    <a
                      href={offer.url}
                      target="_blank"
                      rel="noreferrer"
                      aria-label={t('money.offers.open', { site: domain })}
                      className="mono inline-flex min-w-0 items-center gap-0.5 text-sky hover:underline"
                    >
                      <span className="truncate">{domain}</span>
                      <ArrowUpRight className="size-3 shrink-0" aria-hidden="true" />
                    </a>
                  ) : (
                    <span>{t('money.offers.file')}</span>
                  )}
                  <span className="num shrink-0">{fullDate(offer.as_of)}</span>
                </p>
              </motion.li>
            )
          })}
        </ul>
        <table className="hidden w-full table-fixed border-collapse @[30rem]:table">
          <colgroup>
            <col />
            <col className="w-[4.2rem]" />
            <col className="w-[4.7rem]" />
            <col className="w-[6.1rem]" />
            <col className="w-[8.6rem]" />
          </colgroup>
          <thead className="sticky top-0 z-[1] bg-white">
            <tr>
              <th scope="col" className={head}>{t('money.offers.bank')}</th>
              <th scope="col" className={cn(head, 'text-right')}>{t('money.offers.rate')}</th>
              <th scope="col" className={head}>{t('money.offers.term')}</th>
              <th scope="col" className={head}>{t('money.offers.flexible')}</th>
              <th scope="col" className={head}>{t('money.offers.source')}</th>
            </tr>
          </thead>
          <tbody>
            {offers.map((offer) => {
              const domain = host(offer.url)
              const fresh = offer.key === freshKey
              return (
                <motion.tr
                  key={offer.id}
                  initial={still ? false : { opacity: 0, y: -6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                  className={cn('transition-colors duration-700', fresh && 'bg-violet-wash/60')}
                >
                  <td className={cell}>
                    <div className="flex items-start gap-2">
                      <span className="flex h-[1.025rem] shrink-0 items-center">
                        <Favicon domain={domain || offer.bank} size={18} />
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-[0.82rem] leading-tight text-quiet">
                          <span translate="no" className="font-semibold text-ink">{offer.bank}</span> · <span translate="no">{productName(offer, lang)}</span>
                        </p>
                        {best?.id === offer.id && (
                          <p className="mt-1.5 inline-flex max-w-full items-center gap-1 rounded-full bg-brand-wash px-1.5 py-[2px] text-[0.64rem] leading-none font-medium text-brand-ink">
                            <span className="size-1.5 shrink-0 rounded-full bg-brand-strong" />
                            <span className="truncate">{t('money.offers.best')}</span>
                          </p>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className={cn(cell, 'text-right')}>
                    <span className="figure text-[1rem] leading-none font-semibold text-ink">{rate(offer.rate)}</span>
                  </td>
                  <td className={cn(cell, 'num text-[0.76rem] leading-tight text-ink')}>
                    {offer.term_months ? t('money.offers.term.months', { n: offer.term_months }) : t('money.offers.term.none')}
                  </td>
                  <td className={cn(cell, 'text-[0.76rem] leading-tight')}>
                    <span className={cn('inline-flex items-center gap-1', offer.flexible ? 'text-ink' : 'text-quiet')}>
                      {offer.flexible ? (
                        <Check className="size-3.5 shrink-0 text-profit" strokeWidth={3} aria-hidden="true" />
                      ) : (
                        <Lock className="size-3 shrink-0" aria-hidden="true" />
                      )}
                      {t(offer.flexible ? 'money.offers.flexible.yes' : 'money.offers.flexible.no')}
                    </span>
                  </td>
                  <td className={cell}>
                    {offer.source === 'web' && offer.url ? (
                      <a
                        href={offer.url}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={t('money.offers.open', { site: domain })}
                        className="mono flex w-fit max-w-full items-center gap-0.5 pt-0.5 text-[0.68rem] leading-tight text-sky hover:underline"
                      >
                        <span className="truncate">{domain}</span>
                        <ArrowUpRight className="size-3 shrink-0" aria-hidden="true" />
                      </a>
                    ) : (
                      <span className="text-[0.72rem] leading-tight text-quiet">{t('money.offers.file')}</span>
                    )}
                    <p className="num mt-0.5 text-[0.68rem] leading-tight text-quiet">{fullDate(offer.as_of)}</p>
                  </td>
                </motion.tr>
              )
            })}
            {/* Where the next rate will land. */}
            <tr aria-hidden="true">
              <td />
              <td className="px-2 text-right">
                <span data-anchor="offers-next" className="inline-block h-8 w-8" />
              </td>
              <td colSpan={3} />
            </tr>
          </tbody>
        </table>
        {investments.length > 0 && (
          <section aria-label={t('money.invest.title')}>
            <h3 className="border-b border-line bg-cloud/70 px-3.5 py-1.5 font-sans text-[0.68rem] leading-tight font-medium tracking-normal text-quiet">{t('money.invest.title')}</h3>
            <InvestList options={investments} freshKey={freshInvest} />
          </section>
        )}
        {offers.length === 0 && investments.length === 0 && (
          <div className="min-h-0 flex-1 @[30rem]:-mt-10">
            <Empty>{t('money.offers.empty')}</Empty>
          </div>
        )}
      </div>
    </Window>
  )
}
