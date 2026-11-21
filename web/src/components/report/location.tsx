// Location and market: what is around the owner's spot (competitors, places that bring
// customers, people living near), then the district's official statistics, two plain readings
// of them, and the owner's figures against typical ranges. Facts only, no verdict on the place.

import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Notice, PageError, SourceLink, Why } from '@/components/app/parts'
import { Benchmark } from '@/components/market/benchmark'
import { Card } from '@/components/market/card'
import { IndicatorRow, LeadIndicator } from '@/components/market/indicators'
import { Readings } from '@/components/market/readings'
import { SpotCards } from '@/components/start/intake-parts'
import { Skeleton } from '@/components/ui/skeleton'
import { api, startApi, type BusinessView, type Site, type SuggestedSpot } from '@/lib/api'
import { useMarket, useSetPoint, useSite } from '@/lib/business'
import { number, tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { ICONS, SectionHead, Window } from './kit'
import { shapeOf, ShapeSwatch } from './sketch'
import { HexMap, HexMapLegend } from '@/components/map'

const same = (text: string) => text
const MONEY = new Set(['wages', 'retail', 'catering'])
export const RADIUS = 500
const FIRST_ROWS = 6

function Around({ site }: { site: Site }) {
  const { t } = useTranslation()
  const lang = useLang()
  const fix = lang === 'uz' ? tidy : same
  const [all, setAll] = useState(false)
  const rivals = site.competitors
  const helpers = site.complements
  const people = site.residents
  if (!rivals || !helpers || !people) return null
  const unit = lang === 'uz' ? t('market.site.unit') : null
  const radius = number(site.radius)
  const kinds = rivals.categories.filter((c) => c.count > 0)
  const rows = all ? rivals.items : rivals.items.slice(0, FIRST_ROWS)

  return (
    <div className="space-y-4">
      <div className="relative overflow-hidden rounded-[20px] bg-ink p-6 text-white">
        <div className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(90%_90%_at_100%_0%,#000_10%,transparent_70%)]" />
        <div className="relative flex items-start justify-between gap-4">
          <h3 className="font-sans text-[0.92rem] font-medium tracking-normal text-white/75">{t('market.site.competitors', { radius })}</h3>
          <Why tone="dark">
            <div className="space-y-2.5">
              {site.caveats.map((caveat) => (
                <p key={caveat.code}>{caveat.text}</p>
              ))}
            </div>
          </Why>
        </div>
        {site.competitors_countable === false ? (
          // A kind the open map has no category for: no count, said plainly.
          <p className="relative mt-3 max-w-[40ch] text-[1.05rem] leading-relaxed text-white/90">{t('market.site.cantCount')}</p>
        ) : (
          <p className="relative mt-2 flex flex-wrap items-baseline gap-x-2.5 leading-none">
            <span className="text-[1rem] text-white/70">{t('market.site.atLeast')}</span>
            <span className="figure text-[clamp(3.2rem,6vw,4.2rem)] font-semibold">{number(rivals.count)}</span>
            {unit && <span className="text-[1rem] text-white/70">{unit}</span>}
          </p>
        )}
        {kinds.length > 0 && (
          <ul className="relative mt-4 flex flex-wrap gap-1.5">
            {kinds.map((kind) => (
              <li key={kind.key} className="flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-[0.82rem] text-white/85">
                <ShapeSwatch shape={shapeOf(kind.key, rivals.categories)} />
                {fix(kind.name)} <span className="num font-semibold text-white">{number(kind.count)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <dl className="grid grid-cols-2 gap-3">
        <div className="rounded-[18px] border border-line bg-white p-4">
          <dt className="text-[0.82rem] leading-snug text-quiet">{t('market.site.residents', { radius })}</dt>
          <dd className="mt-2 flex flex-wrap items-baseline gap-x-1.5">
            <span className="text-[0.82rem] text-quiet">{t('market.site.about')}</span>
            <span className="num text-[1.55rem] font-semibold leading-none text-ink">{number(people.count)}</span>
          </dd>
        </div>
        <div className="rounded-[18px] border border-line bg-white p-4">
          <dt className="text-[0.82rem] leading-snug text-quiet">{t('market.site.complements')}</dt>
          <dd className="mt-2 flex flex-wrap items-baseline gap-x-1.5">
            <span className="text-[0.82rem] text-quiet">{t('market.site.atLeast')}</span>
            <span className="num text-[1.55rem] font-semibold leading-none text-ink">{number(helpers.count)}</span>
          </dd>
        </div>
      </dl>

      <div className="rounded-[20px] border border-line bg-white p-5">
        <h3 className="font-sans text-[0.95rem] font-semibold tracking-normal text-ink">{t('market.site.nearest')}</h3>
        {rivals.items.length === 0 ? (
          <p className="mt-2 text-[0.9rem] leading-relaxed text-quiet">{t('market.site.none', { radius })}</p>
        ) : (
          <>
            <ol className="mt-1">
              {rows.map((place, index) => (
                <li key={`${place.lat},${place.lon},${index}`} className="flex items-center gap-3 border-b border-line py-2.5 last:border-b-0">
                  <ShapeSwatch shape={shapeOf(place.category, rivals.categories)} className="size-3.5" />
                  <div className="min-w-0 flex-1">
                    <p className={cn('truncate text-[0.94rem] leading-snug', place.name ? 'font-medium text-ink' : 'italic text-quiet')}>
                      {place.name ?? t('market.site.unnamed')}
                    </p>
                    <p className="truncate text-[0.8rem] text-quiet">{fix(place.category_name)}</p>
                  </div>
                  <p className="num shrink-0 text-[0.92rem] font-medium text-ink">{t('market.site.metres', { n: number(place.distance_m) })}</p>
                </li>
              ))}
            </ol>
            {rivals.items.length > FIRST_ROWS && (
              <button
                type="button"
                onClick={() => setAll((value) => !value)}
                className="mt-2 text-[0.88rem] font-medium text-brand-ink underline decoration-brand/35 underline-offset-4 hover:decoration-brand"
              >
                {all ? t('market.site.showLess') : t('market.site.showAll', { n: number(rivals.items.length) })}
              </button>
            )}
          </>
        )}
        {helpers.categories.some((c) => c.count > 0) && (
          <div className="mt-5 border-t border-line pt-4">
            <h3 className="font-sans text-[0.95rem] font-semibold tracking-normal text-ink">{t('market.site.complements')}</h3>
            <ul className="mt-2.5 flex flex-wrap gap-1.5">
              {helpers.categories
                .filter((c) => c.count > 0)
                .map((kind) => (
                  <li key={kind.key} className="rounded-full bg-frost px-2.5 py-1 text-[0.82rem] text-ink">
                    {fix(kind.name)} <span className="num font-semibold">{number(kind.count)}</span>
                  </li>
                ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}

/** The map of the spot: agent B's hexagon map (residents, walking rings, competitors by shape). */
function MapWindow({
  site,
  loading,
  spots,
  onPick,
}: {
  site: Site | undefined
  loading: boolean
  spots: SuggestedSpot[]
  onPick: (index: number) => void
}) {
  const { t } = useTranslation()
  const lang = useLang()
  return (
    <Window
      title={site?.competitors?.headline ?? t('report.location.map')}
      icon={<ICONS.MapPinned />}
      status={site?.data_date ? <span className="mono text-[0.72rem] text-quiet">{site.data_date}</span> : undefined}
      bodyClassName="p-0 sm:p-0"
    >
      {loading ? (
        <Skeleton className="h-[26rem] w-full rounded-none sm:h-[34rem]" />
      ) : site?.point ? (
        <>
          <HexMap key={lang} lang={lang} point={site.point} site={site} radius={site.radius} className="h-[26rem] w-full sm:h-[34rem]" />
          <div className="border-t border-line px-4 py-3">
            <HexMapLegend site={site} radius={site.radius} compact />
          </div>
          <p className="border-t border-line px-4 py-2.5 text-[0.72rem] text-quiet">{site.attribution}</p>
        </>
      ) : spots.length > 0 && site?.start ? (
        <HexMap key={lang} lang={lang} point={null} start={site.start} suggestions={spots} onSuggestion={onPick} className="h-[22rem] w-full sm:h-[28rem]" />
      ) : (
        <div className="dotgrid grid aspect-[4/3] place-items-center bg-cloud p-6 text-center text-[0.95rem] text-quiet">
          {t('report.location.noPoint')}
        </div>
      )}
    </Window>
  )
}

export function LocationSection({ view, number: n }: { view: BusinessView; number: number }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = view.business.id
  const market = useMarket(id)
  const site = useSite(id, RADIUS)
  const fix = lang === 'uz' ? tidy : same
  const data = market.data

  // No exact spot (none saved, or the district's middle the intake used without a pin): Centrix
  // suggests three spots in the district, and "Set as my spot" saves one as the business's point.
  const places = useQuery({ queryKey: ['places'], queryFn: api.places, staleTime: Infinity })
  const mapMeta = useQuery({ queryKey: ['map-meta'], queryFn: startApi.mapMeta, staleTime: Infinity })
  const named = (view.business.district ?? '').trim().toLowerCase()
  const districtCode =
    data?.district?.code ??
    places.data?.regions.flatMap((r) => r.districts).find((d) => named && d.names.uz.toLowerCase() === named)?.code ??
    null
  const centre = mapMeta.data?.districts.find((d) => d.code === districtCode) ?? null
  const spot = site.data?.point
  const atCentre = !!spot && !!centre && Math.abs(spot.lat - centre.lat) < 1e-5 && Math.abs(spot.lon - centre.lon) < 1e-5
  const noExact = site.data?.status === 'no_point' || (site.data?.status === 'ok' && atCentre)
  // Neither a spot nor a district (Tashkent as a whole): the three best spots across the city.
  const cityLevel = site.data?.status === 'no_point' && !!data && !places.isPending && !districtCode
  const scope = cityLevel ? 'all' : districtCode
  const suggestions = useQuery({
    queryKey: ['suggest', view.business.business_type, view.business.custom?.competitors.join(','), scope, lang],
    queryFn: ({ signal }) => startApi.suggest(view.business.custom ?? view.business.business_type, scope!, lang, signal),
    enabled: noExact && (cityLevel || !!districtCode?.startsWith('1726')),
    staleTime: Infinity,
    retry: false,
  })
  const spots = noExact && suggestions.data?.available ? suggestions.data.spots : []
  const setPoint = useSetPoint(id, RADIUS)
  const [saving, setSaving] = useState<number | null>(null)
  const pickSpot = (index: number) => {
    const chosen = spots[index]
    if (!chosen || setPoint.isPending) return
    setSaving(index)
    setPoint.mutate({ lat: chosen.lat, lon: chosen.lon }, { onSettled: () => setSaving(null) })
  }

  const placeName = data?.district?.name ?? data?.region?.name ?? ''
  const fullPlace = [data?.district?.name, data?.region?.name].filter(Boolean).join(', ')
  const lead = data?.indicators.find((item) => item.key === 'population') ?? data?.indicators[0]
  const others = data?.indicators.filter((item) => item !== lead) ?? []
  const hasMoney = others.some((item) => MONEY.has(item.key) && item.previous)
  const missing = data?.missing.map((key) => t(`market.ind.${key}`, { defaultValue: key })) ?? []

  return (
    <>
      <SectionHead
        number={n}
        icon={<ICONS.MapPinned />}
        kicker={t('report.nav.location')}
        title={placeName ? t('market.title', { place: fix(placeName) }) : t('market.titleGeneric')}
        lead={t('market.lead')}
      />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <MapWindow site={site.data} loading={site.isLoading} spots={site.data?.point ? [] : spots} onPick={pickSpot} />
        {site.data && site.data.status === 'ok' ? <Around site={site.data} /> : null}
      </div>
      {spots.length > 0 && (
        <section aria-labelledby="suggested-spots" className="mt-6 rounded-[20px] border border-line bg-white p-5 sm:p-6">
          <h3 id="suggested-spots" className="font-sans text-[1.02rem] font-semibold tracking-normal text-ink">
            {t('report.location.suggest.title')}
          </h3>
          <p className="mt-1.5 max-w-[68ch] text-[0.92rem] leading-relaxed text-quiet">
            {t(
              cityLevel ? 'report.location.suggest.city' : atCentre ? 'report.location.suggest.fromCentre' : 'report.location.suggest.noPoint',
            )}
          </p>
          <SpotCards
            spots={spots}
            rule={suggestions.data?.rule}
            onPick={pickSpot}
            actionLabel={t('report.location.suggest.set')}
            busy={saving}
            className="mt-4"
          />
          {setPoint.isError && (
            <p role="alert" className="mt-3 text-[0.88rem] font-medium text-loss">
              {t('report.location.suggest.failed')}
            </p>
          )}
        </section>
      )}
      {site.data && site.data.sources.length > 0 && (
        <p className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[0.8rem] text-quiet">
          {site.data.sources.map((source) => (
            <SourceLink key={source.id} href={source.url}>
              {source.title}
            </SourceLink>
          ))}
        </p>
      )}

      <div className="mt-14">
        <h3 className="text-[clamp(1.3rem,2vw,1.6rem)] font-semibold leading-tight text-ink">{t('market.stats.title')}</h3>
        <p className="mt-2 max-w-[60ch] text-[0.98rem] leading-relaxed text-quiet">{t('market.stats.lead')}</p>
      </div>
      <div className="mt-6">
        {market.isError ? (
          <PageError onRetry={() => void market.refetch()} />
        ) : !data ? (
          <Skeleton className="h-64 rounded-[20px]" />
        ) : !data.available ? (
          <Notice level="info">
            <p className="font-medium">{t('market.unavailable.title')}</p>
            <p className="mt-1 text-quiet">{t('market.unavailable.text')}</p>
          </Notice>
        ) : lead ? (
          <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
            <div className="dotgrid-dark relative flex flex-col overflow-hidden rounded-[20px] bg-ink p-6 text-white sm:p-8">
              <LeadIndicator
                indicator={lead}
                businesses={data.indicators.find((item) => item.key === 'businesses') ?? null}
                place={fix(fullPlace)}
                fix={fix}
              />
            </div>
            {others.length > 0 && (
              <Card title={t('market.others')}>
                <ul>
                  {others.map((indicator) => (
                    <IndicatorRow key={indicator.key} indicator={indicator} fix={fix} />
                  ))}
                </ul>
                {hasMoney && <p className="mt-5 border-t border-line pt-4 text-[0.82rem] text-quiet">{t('market.nominal')}</p>}
              </Card>
            )}
          </div>
        ) : (
          <Notice level="warning">{t('market.empty')}</Notice>
        )}
      </div>

      {data?.available && (
        <div className="mt-10 space-y-10">
          <Readings indicators={data.indicators} check={view.inputs.assumptions.avg_check} lang={lang} />
          {missing.length > 0 && lead && <p className="text-[0.85rem] text-quiet">{t('market.missing', { list: missing.join(', ') })}</p>}
        </div>
      )}
      <div className="mt-10">
        <Benchmark view={view} lang={lang} businessId={id} />
      </div>
    </>
  )
}
