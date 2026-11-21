// Taxes: what the plan pays in a year, the cheaper road if there is one, the regimes side by
// side for each legal form, and the dates to pay. Every sum is the tax calculator's.

import { CalendarDays, CircleCheck, Info, LoaderCircle, Sparkles, TrendingDown } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import { ctaBrand, Notice, Why } from '@/components/app/parts'
import { RegimeBars, RegimeDetail } from '@/components/taxes/compare'
import { codedText, shortDate } from '@/components/taxes/dates'
import { Segmented } from '@/components/taxes/segmented'
import type { BusinessView, LegalForm, Regime } from '@/lib/api'
import { scenario, usePatchInputs } from '@/lib/business'
import { compact, money, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { ICONS, SectionHead, Window } from './kit'

const FORMS: LegalForm[] = ['yatt', 'mchj']

interface Applied {
  form: LegalForm
  regime: string
  before: number
  after: number
}

/** "Aylanmadan olinadigan soliq: har oy 15-sanagacha; yillik hisobot 15-fevralgacha."
 *  becomes a name and its dates, so each date gets its own line. */
function splitDeadlines(text: string): { name: string; when: string[] }[] {
  return text
    .split(/(?<=\.)\s+(?=\p{Lu})/u)
    .map((sentence) => {
      const at = sentence.indexOf(':')
      if (at < 0) return { name: '', when: [sentence.replace(/\.$/, '')] }
      const when = sentence
        .slice(at + 1)
        .replace(/\.$/, '')
        .split(';')
        .map((part) => part.trim())
        .filter(Boolean)
        .map((part) => part[0].toLocaleUpperCase() + part.slice(1))
      return { name: sentence.slice(0, at).trim(), when }
    })
}

/** The cheapest choice the owner could actually make, across both legal forms. */
export function cheapestOption(view: BusinessView): { form: LegalForm; regime: Regime } | null {
  const tax = view.results.tax
  return FORMS.flatMap((form) => tax[form].regimes.filter((r) => r.available).map((regime) => ({ form, regime }))).reduce<{
    form: LegalForm
    regime: Regime
  } | null>((low, option) => (!low || option.regime.total < low.regime.total ? option : low), null)
}

export function currentRegime(view: BusinessView): Regime {
  const a = view.inputs.assumptions
  const regimes = view.results.tax[a.legal_form].regimes
  return regimes.find((r) => r.regime === a.tax_regime) ?? regimes[0]
}

export function TaxesSection({ view, number: n }: { view: BusinessView; number: number }) {
  const { t } = useTranslation()
  const lang = useLang()
  const patch = usePatchInputs(view.business.id)

  const assumptions = view.inputs.assumptions
  const planForm = assumptions.legal_form
  const planRegime = assumptions.tax_regime
  const tax = view.results.tax
  const expected = scenario(view, 'expected')
  const year = Number(assumptions.on_date.slice(0, 4))
  const rulesDate = (tax[planForm] as { rules_version?: string }).rules_version ?? assumptions.on_date

  const current = currentRegime(view)
  const best = cheapestOption(view)
  const saving = best && best.regime.total < current.total ? current.total - best.regime.total : 0
  const otherForm: LegalForm = planForm === 'yatt' ? 'mchj' : 'yatt'
  const otherLow = tax[otherForm].regimes
    .filter((r) => r.available)
    .reduce<number | null>((low, r) => (low === null || r.total < low ? r.total : low), null)

  const [form, setForm] = useState<LegalForm>(planForm)
  const [picked, setPicked] = useState<string>(planRegime)
  const [target, setTarget] = useState<string | null>(null)
  const [applied, setApplied] = useState<Applied | null>(null)

  const comparison = tax[form]
  const selected = comparison.regimes.find((r) => r.regime === picked) ?? comparison.regimes[0]
  const scale = Math.max(...FORMS.flatMap((f) => tax[f].regimes.map((r) => r.total)))

  const apply = (toForm: LegalForm, toRegime: string) => {
    const before = current.total
    setTarget(`${toForm}:${toRegime}`)
    setApplied(null)
    patch.mutate(
      { assumptions: { legal_form: toForm, tax_regime: toRegime } },
      {
        onSuccess: (next) => {
          const after = next.results.tax[toForm].regimes.find((r) => r.regime === toRegime)?.total ?? 0
          setApplied({ form: toForm, regime: toRegime, before, after })
        },
        onSettled: () => setTarget(null),
      },
    )
  }

  const chooseBest = () => {
    if (!best) return
    setForm(best.form)
    setPicked(best.regime.regime)
    apply(best.form, best.regime.regime)
  }

  const formName = (f: LegalForm) => t(`taxes.form.${f}`)
  const deadlines = [...splitDeadlines(t(`tax.deadline.${planRegime}`)), ...splitDeadlines(t('tax.deadline.social'))]
  const warnings = [...tax[planForm].warnings]
  if (!current.available) warnings.unshift({ code: 'chosen_regime_unavailable', params: {} })

  return (
    <>
      <SectionHead number={n} icon={<ICONS.Landmark />} kicker={t('report.nav.taxes')} title={t('taxes.title')} lead={t('taxes.lead')} />

      {/* The answer first: what the plan pays, and the cheaper road if there is one. */}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="relative overflow-hidden rounded-[20px] border border-line bg-white p-6 sm:p-8">
          <div className="flex items-center justify-between gap-4">
            <p className="text-[0.95rem] font-medium text-quiet">{t('taxes.hero.label')}</p>
            <Why>{t('taxes.why.hero', { sales: money(expected.annual_sales, lang) })}</Why>
          </div>
          <Figure
            value={current.total}
            lang={lang}
            className="figure mt-4 block text-[clamp(2.6rem,6vw,4.2rem)] font-semibold leading-[0.95] text-ink"
          />
          <p className="mt-5 max-w-[42ch] text-[1.02rem] leading-relaxed text-ink/85">
            {t('taxes.hero.sentence', { form: formName(planForm), regime: t(`regime.${planRegime}`) })}
          </p>
          {expected.annual_sales > 0 && (
            <div className="mt-6 max-w-[26rem]">
              <div className="flex h-2 overflow-hidden rounded-full bg-frost" aria-hidden="true">
                <div
                  className="h-full rounded-full bg-brand transition-[width] duration-700"
                  style={{ width: `${Math.min(100, (current.total / expected.annual_sales) * 100)}%` }}
                />
              </div>
              <p className="mt-2 text-[0.88rem] text-quiet">
                {t('taxes.hero.share', { share: percent(current.total / expected.annual_sales, 1) })}
              </p>
            </div>
          )}
        </div>

        <div
          className={cn(
            'relative flex flex-col overflow-hidden rounded-[20px] border p-6 sm:p-8',
            saving > 0 && best ? 'border-profit/25 bg-profit-wash' : 'border-line bg-cloud',
          )}
        >
          {saving > 0 && best ? (
            <>
              <p className="flex items-center gap-2 text-[1rem] font-semibold text-ink">
                <TrendingDown className="size-5 text-profit" aria-hidden="true" />
                {t('taxes.hero.cheaper')}
              </p>
              <p className="mt-3 max-w-[40ch] text-[0.96rem] leading-relaxed text-ink/80">
                {t('taxes.hero.cheaperText', { form: formName(best.form), regime: t(`regime.${best.regime.regime}`) })}
              </p>
              <p className="mt-3 flex flex-wrap items-baseline gap-x-2">
                <Figure value={saving} lang={lang} className="figure text-[clamp(2rem,3.6vw,2.7rem)] font-semibold leading-none text-profit" />
                <span className="text-[0.88rem] text-quiet">{t('common.perYear')}</span>
              </p>
              {best.form === 'yatt' && planForm === 'mchj' && (
                <p className="mt-4 flex max-w-[42ch] gap-2 text-[0.86rem] leading-relaxed text-ink/75">
                  <Info className="mt-0.5 size-4 shrink-0 text-quiet" aria-hidden="true" />
                  {t('taxes.hero.yattNote')}
                </p>
              )}
              <div className="mt-auto pt-6">
                <button
                  type="button"
                  onClick={chooseBest}
                  disabled={patch.isPending}
                  aria-busy={target === `${best.form}:${best.regime.regime}`}
                  className={ctaBrand}
                >
                  {target === `${best.form}:${best.regime.regime}` ? (
                    <LoaderCircle className="size-4.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Sparkles className="size-4.5" aria-hidden="true" />
                  )}
                  {target === `${best.form}:${best.regime.regime}` ? t('taxes.apply.pending') : t('taxes.hero.use')}
                </button>
                <p className="mt-2.5 text-[0.84rem] text-quiet">{t('taxes.apply.hint')}</p>
              </div>
            </>
          ) : (
            <>
              <p className="flex items-center gap-2 text-[1rem] font-semibold text-ink">
                <CircleCheck className="size-5 text-profit" aria-hidden="true" />
                {t('taxes.hero.best')}
              </p>
              <p className="mt-3 max-w-[40ch] text-[0.96rem] leading-relaxed text-ink/80">{t('taxes.hero.bestText')}</p>
              {otherLow !== null && (
                <p className="mt-4 max-w-[40ch] text-[0.9rem] leading-relaxed text-quiet">
                  {t('taxes.hero.other', { form: formName(otherForm), amount: compact(otherLow, lang) })}
                </p>
              )}
            </>
          )}
        </div>
      </div>

      <div aria-live="polite">
        {applied && (
          <Notice level="good" className="mt-4">
            {t('taxes.apply.done', {
              form: formName(applied.form),
              regime: t(`regime.${applied.regime}`),
              before: compact(applied.before, lang),
              after: compact(applied.after, lang),
            })}
          </Notice>
        )}
        {patch.isError && !patch.isPending && (
          <Notice level="danger" className="mt-4">
            {t('taxes.apply.failed')}
          </Notice>
        )}
      </div>

      {/* Compare: the regimes for the chosen legal form. */}
      <Window
        className="mt-6"
        title={t('taxes.compare.title')}
        icon={<ICONS.Landmark />}
        status={
          <Segmented
            label={t('taxes.form.label')}
            value={form}
            onChange={(next) => {
              setForm(next)
              setApplied(null)
            }}
            options={FORMS.map((f) => ({
              value: f,
              label: (
                <span>
                  {formName(f)}
                  <span className="sr-only">, {t(`taxes.form.${f}.long`)}</span>
                </span>
              ),
            }))}
          />
        }
      >
        <p className="max-w-[64ch] text-[0.9rem] text-quiet">{t('tax.compare_note', { sales: money(expected.annual_sales, lang) })}</p>
        <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-10">
          <div>
            <RegimeBars
              regimes={comparison.regimes}
              scale={scale}
              selected={selected.regime}
              onSelect={setPicked}
              cheapest={comparison.cheapest}
              planned={form === planForm ? planRegime : null}
              lang={lang}
              year={year}
            />
            <p className="mt-4 text-[0.84rem] text-quiet">{t('taxes.compare.pick')}</p>
          </div>
          <div className="rounded-2xl border border-line bg-cloud p-5 sm:p-6">
            <RegimeDetail
              form={form}
              regime={selected}
              planned={form === planForm && selected.regime === planRegime}
              pending={target === `${form}:${selected.regime}`}
              onApply={() => apply(form, selected.regime)}
              lang={lang}
              year={year}
            />
          </div>
        </div>
      </Window>

      {/* When to pay, and what else to know. */}
      <div className="mt-6 grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Window title={t('tax.deadlines')} icon={<CalendarDays />}>
          <p className="-mt-1 mb-5 text-[0.88rem] text-quiet">{t('taxes.deadlines.hint', { regime: t(`regime.${planRegime}`) })}</p>
          <ul className="space-y-6">
            {deadlines.map((item, i) => (
              <li key={i}>
                {item.name && <p className="font-heading text-[0.96rem] font-semibold text-ink">{item.name}</p>}
                <ul className="mt-3 space-y-3">
                  {item.when.map((line) => {
                    const day = /(\d{1,2})/.exec(line)?.[1]
                    return (
                      <li key={line} className="flex items-center gap-3.5">
                        <span
                          aria-hidden="true"
                          className="flex h-12 w-11 shrink-0 flex-col items-center overflow-hidden rounded-[10px] border border-line bg-white shadow-card"
                        >
                          <span className="block h-2.5 w-full bg-brand" />
                          <span className="grid flex-1 place-items-center">
                            {day ? (
                              <span className="figure text-[1.05rem] font-semibold leading-none text-ink">{day}</span>
                            ) : (
                              <CalendarDays className="size-4.5 text-brand-ink" />
                            )}
                          </span>
                        </span>
                        <span className="text-[0.93rem] leading-snug text-ink/85">{line}</span>
                      </li>
                    )
                  })}
                </ul>
              </li>
            ))}
          </ul>
        </Window>

        <Window title={t('taxes.know.title')} icon={<Info />}>
          <div className="space-y-3">
            {warnings.map((w) => (
              <Notice key={w.code} level="warning">
                {codedText(`risk.${w.code}`, w.params, t, lang, year)}
              </Notice>
            ))}
            {tax[planForm].pit_withheld_from_wages > 0 && (
              <Notice level="info">{t('taxes.pit', { amount: money(tax[planForm].pit_withheld_from_wages, lang) })}</Notice>
            )}
            <p className="pt-1 text-[0.84rem] text-quiet">{t('report.taxes.rules', { date: shortDate(rulesDate) })}</p>
          </div>
        </Window>
      </div>
    </>
  )
}
