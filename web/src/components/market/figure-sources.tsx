// For a kind of business the owner named ("private clinic"): there are no typical ranges to
// compare with, so each main figure says where it comes from (the owner, research with its
// source, or a rough average of similar businesses), then the notes to check.

import { Info, Sparkles } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Figure } from '@/components/app/figure'
import { SourceLink } from '@/components/app/parts'
import type { BusinessView, FigureName, Lang } from '@/lib/api'
import { cn } from '@/lib/utils'
import { Card } from './card'

function host(url: string | null | undefined): string {
  if (!url) return ''
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

export function FigureSources({ view, lang, businessId }: { view: BusinessView; lang: Lang; businessId: string }) {
  const { t } = useTranslation()
  const custom = view.business.custom
  if (!custom) return null
  const a = view.inputs.assumptions
  const rows: { key: FigureName; label: string; value: number; money: boolean }[] = [
    { key: 'avg_check', label: t('market.bench.check'), value: a.avg_check, money: true },
    { key: 'customers_per_day', label: t('market.bench.customers'), value: a.customers_per_day.expected, money: false },
    { key: 'startup_cost', label: t('market.bench.startup'), value: view.results.model.funding.startup_total, money: true },
  ]
  const rough = rows.some((row) => custom.figures?.[row.key]?.source === 'rough')

  return (
    <Card title={t('market.sources.title')} hint={t('market.sources.hint')}>
      <ul className="border-t border-line">
        {rows.map((row) => {
          const found = custom.figures?.[row.key]
          const source = found?.source ?? 'owner'
          return (
            <li key={row.key} className="grid gap-x-12 gap-y-2 border-b border-line py-5 last:border-b-0 md:grid-cols-[15rem_minmax(0,1fr)] md:items-center">
              <div>
                <h3 className="font-sans text-[0.92rem] font-medium tracking-normal text-quiet">{row.label}</h3>
                <p className="mt-1.5 leading-none">
                  <Figure value={row.value} lang={lang} form={row.money ? undefined : 'plain'} className="text-[1.6rem] font-semibold text-ink" />
                </p>
              </div>
              <p className={cn('flex items-center gap-2 text-[0.92rem]', source === 'rough' ? 'text-quiet' : 'text-ink')}>
                {source === 'research' && <Sparkles className="size-4 shrink-0 text-violet-ink" aria-hidden="true" />}
                {source === 'research' && found?.url ? (
                  <span>
                    {t('market.sources.research')}{' '}
                    <SourceLink href={found.url}>{host(found.url)}</SourceLink>
                  </span>
                ) : (
                  t(`market.sources.${source}`)
                )}
              </p>
            </li>
          )
        })}
      </ul>
      {rough && <p className="mt-5 max-w-[70ch] text-[0.9rem] leading-relaxed text-quiet">{t('market.sources.roughNote')}</p>}

      {custom.notes.length > 0 && (
        <div className="mt-6 rounded-[16px] bg-cloud p-5">
          <h3 className="font-sans text-[0.95rem] font-semibold tracking-normal text-ink">{t('market.sources.goodToKnow')}</h3>
          <ul className="mt-2.5 space-y-2 text-[0.92rem] leading-relaxed text-ink">
            {custom.notes.map((note) => (
              <li key={note.en} className="flex gap-2.5">
                <Info className="mt-0.5 size-4 shrink-0 text-violet-ink" aria-hidden="true" />
                {note[lang] || note.uz}
              </li>
            ))}
          </ul>
        </div>
      )}

      <Link
        to={`/b/${businessId}`}
        className="mt-6 inline-flex h-11 items-center rounded-full bg-brand-wash px-5 text-[0.92rem] font-semibold text-brand-ink transition-colors hover:bg-brand hover:text-white"
      >
        {t('market.bench.change')}
      </Link>
    </Card>
  )
}
