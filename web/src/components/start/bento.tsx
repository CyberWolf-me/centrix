// What the owner gets, as a bento (layout after Watermelon UI bento-01 / bento-02, MIT).
// Figures are the worked example's, worked out by the server's calculators.

import { BookOpenCheck, Check, FileText, Landmark, MapPinned, Play, ReceiptText, TrendingUp } from 'lucide-react'
import { motion } from 'motion/react'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { AgentCursor } from '@/components/brand/cursor'
import { compact, compactParts } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { useOpenSample, useSamplePreview } from './hooks'

const card = cn(
  'group relative flex flex-col overflow-hidden rounded-[1.4rem] bg-white p-5 sm:p-6',
  'shadow-[inset_0_0_0_1px_rgb(13_27_42/0.07),0_1px_2px_-1px_rgb(13_27_42/0.08),0_2px_4px_0_rgb(13_27_42/0.04),0_24px_40px_-28px_rgb(13_27_42/0.25)]',
)

function Head({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <div className="relative z-10">
      <h3 className="flex items-center gap-2 text-[1.2rem] font-semibold text-ink sm:text-[1.3rem]">
        <span className="grid size-8 place-items-center rounded-xl bg-brand-wash text-brand-ink">{icon}</span>
        {title}
      </h3>
      <p className="mt-2 max-w-[46ch] text-[0.95rem] leading-relaxed text-quiet">{text}</p>
    </div>
  )
}

const HEX = 'M0,-11 L9.5,-5.5 L9.5,5.5 L0,11 L-9.5,5.5 L-9.5,-5.5 Z'

function MapArt({ hot }: { hot: boolean }) {
  const cells: [number, number, number][] = []
  for (let r = -4; r <= 4; r++) {
    for (let c = -9; c <= 9; c++) {
      const x = c * 19 + (r % 2 ? 9.5 : 0)
      const y = r * 16.5
      const d = Math.hypot(x, y)
      if (d > 150) continue
      cells.push([x, y, Math.max(0.08, 0.75 - d / 200 + 0.18 * Math.sin(c * 1.3 + r))])
    }
  }
  return (
    <svg viewBox="-200 -80 400 160" className="h-full w-full" aria-hidden="true">
      {cells.map(([x, y, v], i) => (
        <path key={i} d={HEX} transform={`translate(${x} ${y})`} fill="#1463ff" opacity={v * 0.75} />
      ))}
      <circle r="58" fill="none" stroke="#0d1b2a" strokeOpacity="0.35" strokeDasharray="3 4" />
      <motion.circle
        r="112"
        fill="none"
        stroke="#0d1b2a"
        strokeOpacity="0.25"
        strokeDasharray="3 4"
        animate={{ rotate: hot ? 30 : 0 }}
        transition={{ duration: 1.6, ease: 'easeInOut' }}
      />
      {[
        [-70, -30, 'c'],
        [44, -52, 's'],
        [92, 22, 't'],
        [-24, 50, 'd'],
        [-120, 20, 'c'],
        [130, -40, 's'],
      ].map(([x, y, s], i) => (
        <motion.g key={i} animate={{ scale: hot ? 1.25 : 1 }} transition={{ delay: i * 0.05 }} style={{ x: x as number, y: y as number }}>
          {s === 'c' && <circle r="6" fill="#e5484d" stroke="#fff" strokeWidth="1.8" />}
          {s === 's' && <rect x="-5.5" y="-5.5" width="11" height="11" rx="1.5" fill="#e5484d" stroke="#fff" strokeWidth="1.8" />}
          {s === 't' && <path d="M0 -7 L6.5 5.5 L-6.5 5.5 Z" fill="#e5484d" stroke="#fff" strokeWidth="1.8" />}
          {s === 'd' && <path d="M0 -7 L7 0 L0 7 L-7 0 Z" fill="#e5484d" stroke="#fff" strokeWidth="1.8" />}
        </motion.g>
      ))}
      {[
        [-60, 58, 'M'],
        [70, 60, 'B'],
      ].map(([x, y, l]) => (
        <g key={l as string} transform={`translate(${x} ${y})`}>
          <rect x="-9" y="-9" width="18" height="18" rx="6" fill="#0d1b2a" />
          <text y="4" textAnchor="middle" fontSize="11" fontWeight="700" fill="#fff" fontFamily="Golos Text Variable, sans-serif">
            {l}
          </text>
        </g>
      ))}
      <circle r="13" fill="#1463ff" opacity="0.3" />
      <path d="M0 3 C -8 -6 -10 -10 -10 -15 a10 10 0 0 1 20 0 c0 5 -2 9 -10 18 Z" fill="#0d1b2a" stroke="#fff" strokeWidth="2" />
      <circle cy="-15" r="3.8" fill="#a9c8ff" />
    </svg>
  )
}

export function Bento() {
  const { t } = useTranslation()
  const lang = useLang()
  const preview = useSamplePreview()
  const sample = useOpenSample()
  const [hot, setHot] = useState<string | null>(null)

  const results = preview.data?.results
  const scenarios = results?.model.scenarios ?? []
  const expected = scenarios.find((s) => s.name === 'expected')
  const top = Math.max(1, ...scenarios.map((s) => Math.abs(s.profit_after_loan)))
  const profit = expected ? compactParts(expected.profit_after_loan, lang) : null
  const regimes = (results?.tax.mchj ?? results?.tax.yatt)?.regimes.filter((r) => r.available) ?? []
  const cheapest = regimes.length ? regimes.reduce((a, b) => (b.total < a.total ? b : a)) : null
  const maxTax = Math.max(1, ...regimes.map((r) => r.total))
  const loans = results?.loans?.results ?? []
  const fitting = loans.filter((l) => l.eligible)

  const hover = (id: string) => ({ onPointerEnter: () => setHot(id), onPointerLeave: () => setHot(null) })

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {/* The map, two columns wide. */}
      <div className={cn(card, 'min-h-[22rem] md:col-span-2')} {...hover('map')}>
        <div className="pointer-events-none relative -mx-6 -mt-6 mb-4 h-52 border-b border-line bg-cloud sm:h-56">
          <MapArt hot={hot === 'map'} />
        </div>
        <Head icon={<MapPinned className="size-4.5" />} title={t('start.bento.map.t')} text={t('start.bento.map.d')} />
      </div>

      {/* Profit by scenario, bars after bento-02. */}
      <div className={cn(card, 'min-h-[22rem]')} {...hover('profit')}>
        <p className="text-[0.72rem] font-semibold tracking-[0.08em] text-quiet uppercase">{t('start.bento.profit.unit')}</p>
        <p className="figure mt-1 text-[2.6rem] leading-none font-semibold text-ink">
          {profit ? profit.text : '—'}
          {profit && <span className="ml-1.5 text-[1rem] font-medium tracking-normal text-quiet">{profit.unit}</span>}
        </p>
        <div className="mt-5 flex h-28 items-end gap-3">
          {(scenarios.length ? scenarios : [null, null, null]).map((s, i) => {
            const h = s ? Math.max(0.08, Math.abs(s.profit_after_loan) / top) : 0.3
            const loss = !!s && s.profit_after_loan < 0
            return (
              <div key={s?.name ?? i} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
                <motion.div
                  className={cn('w-full rounded-t-lg', loss ? 'bg-loss/80' : s?.name === 'expected' ? 'bg-brand' : 'bg-brand/45')}
                  initial={false}
                  animate={{ height: `${(hot === 'profit' ? Math.min(1, h * 1.06) : h) * 100}%` }}
                  transition={{ type: 'spring', stiffness: 200, damping: 20 }}
                />
                <span className="text-[0.75rem] text-quiet">{t(`start.bento.scenario.${s?.name ?? ['bad', 'expected', 'good'][i]}`)}</span>
              </div>
            )
          })}
        </div>
        <div className="mt-auto pt-5">
          <Head icon={<TrendingUp className="size-4.5" />} title={t('start.bento.profit.t')} text={t('start.bento.profit.d')} />
        </div>
      </div>

      {/* Taxes, three regimes as status rows. */}
      <div className={card}>
        <Head icon={<ReceiptText className="size-4.5" />} title={t('start.bento.tax.t')} text={t('start.bento.tax.d')} />
        <ul className="mt-5 space-y-3">
          {regimes.map((regime) => {
            const best = regime.regime === cheapest?.regime
            return (
              <li key={regime.regime}>
                <div className="flex items-baseline justify-between gap-2 text-[0.82rem]">
                  <span className={cn('truncate font-medium', best ? 'text-ink' : 'text-quiet')}>{t(`regime.${regime.regime}`)}</span>
                  <span className="num shrink-0 text-ink">{compact(regime.total, lang)}</span>
                </div>
                <div className="mt-1.5 flex gap-[3px]">
                  {Array.from({ length: 16 }, (_, i) => (
                    <span
                      key={i}
                      className={cn(
                        'h-1.5 flex-1 rounded-sm',
                        i < Math.round((regime.total / maxTax) * 16) ? (best ? 'bg-brand' : 'bg-ink/25') : 'bg-line',
                      )}
                    />
                  ))}
                </div>
                {best && (
                  <span className="mt-1.5 inline-flex items-center gap-1 rounded-full bg-brand-wash px-2 py-0.5 text-[0.72rem] font-semibold text-brand-ink">
                    <Check className="size-3" aria-hidden="true" />
                    {t('start.bento.tax.best')}
                  </span>
                )}
              </li>
            )
          })}
          {!regimes.length && Array.from({ length: 3 }, (_, i) => <li key={i} className="h-8 animate-pulse rounded-lg bg-cloud" />)}
        </ul>
      </div>

      {/* Loans: real products from the banks' public pages. */}
      <div className={card}>
        <Head icon={<Landmark className="size-4.5" />} title={t('start.bento.loan.t')} text={t('start.bento.loan.d')} />
        <ul className="mt-5 space-y-2">
          {fitting.slice(0, 3).map((loan) => (
            <li key={loan.product_id} className="flex items-center gap-2.5 rounded-xl bg-cloud px-3 py-2">
              <span className="grid size-6 shrink-0 place-items-center rounded-full bg-profit text-white">
                <Check className="size-3.5" aria-hidden="true" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-[0.82rem] font-semibold text-ink">{loan.bank}</span>
                <span translate="no" className="block truncate text-[0.75rem] text-quiet">{loan.product}</span>
              </span>
            </li>
          ))}
          {!fitting.length && Array.from({ length: 3 }, (_, i) => <li key={i} className="h-11 animate-pulse rounded-xl bg-cloud" />)}
        </ul>
        {fitting.length > 0 && (
          <p className="mt-3 text-[0.82rem] font-medium text-profit">{t('start.bento.loan.fits', { n: fitting.length })}</p>
        )}
      </div>

      {/* Sources. */}
      <div className={card}>
        <Head icon={<BookOpenCheck className="size-4.5" />} title={t('start.bento.sources.t')} text={t('start.bento.sources.d')} />
        <ul className="mt-5 space-y-2">
          {[
            ['stat.uz', 'start.bento.src.stat'],
            ['soliq.uz', 'start.bento.src.soliq'],
            ['lex.uz', 'start.bento.src.lex'],
            ['openstreetmap.org', 'start.bento.src.osm'],
          ].map(([site, key]) => (
            <li key={site} className="flex items-center justify-between gap-2 border-b border-dashed border-line pb-2 last:border-0">
              <span className="mono truncate text-[0.82rem] text-ink">{site}</span>
              <span className="shrink-0 text-[0.78rem] text-quiet">{t(key)}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* The plan, full width, with cursors at work (after bento-01). */}
      <div className={cn(card, 'gap-6 p-0! md:col-span-3 md:flex-row')} {...hover('plan')}>
        <div className="flex flex-1 flex-col items-start justify-center gap-4 p-6 md:p-8">
          <Head icon={<FileText className="size-4.5" />} title={t('start.bento.plan.t')} text={t('start.bento.plan.d')} />
          <button
            type="button"
            onClick={() => sample.mutate()}
            disabled={sample.isPending || sample.isSuccess}
            className="inline-flex h-11 items-center gap-2 rounded-full bg-ink pr-5 pl-4 text-[0.92rem] font-semibold text-white transition-[background-color,transform] hover:bg-ink-soft active:scale-[0.97] disabled:cursor-progress"
          >
            <Play className="size-3.5 fill-current" aria-hidden="true" />
            {sample.isPending || sample.isSuccess ? t('start.example.opening') : t('start.example')}
          </button>
        </div>
        <div className="relative min-h-[16rem] flex-1 overflow-hidden pt-6 pl-6 md:pt-8">
          <div className="relative h-full min-h-[15rem] rounded-tl-2xl border-t border-l border-line bg-cloud p-5 pt-6">
            <p className="font-heading text-[0.95rem] font-semibold text-ink">{t('start.bento.plan.doc')}</p>
            {[0.8, 1, 0.85, 0.92, 0.6].map((w, i) => (
              <motion.div
                key={i}
                className={cn('mt-3 h-2.5 rounded-md', i === 0 ? 'bg-ink/15' : 'bg-ink/[0.07]')}
                initial={false}
                animate={{ width: `${(hot === 'plan' ? w * 0.94 : w) * 100}%` }}
                transition={{ duration: 0.7, delay: i * 0.06, ease: 'easeOut' }}
              />
            ))}
            <motion.div
              className="absolute top-16 left-[18%]"
              initial={false}
              animate={hot === 'plan' ? { x: 36, y: 14 } : { x: 0, y: 0 }}
              transition={{ duration: 0.7, ease: 'easeOut' }}
            >
              <AgentCursor role="writer" label={t('money.cursor.writer')} />
            </motion.div>
            <motion.div
              className="absolute right-[22%] bottom-12"
              initial={false}
              animate={hot === 'plan' ? { x: -28, y: -16 } : { x: 0, y: 0 }}
              transition={{ duration: 0.7, ease: 'easeOut' }}
            >
              <AgentCursor role="analyst" label={t('money.cursor.analyst')} />
            </motion.div>
          </div>
        </div>
      </div>
    </div>
  )
}
