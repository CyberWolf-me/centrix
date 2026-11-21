// The business plan: the document the owner takes to the bank. Folded, the section shows the
// cover and the contents; "Read the plan" unfolds the whole document in the page. The PDF is
// printed by the server from the same plan.

import { useMutation, useQuery } from '@tanstack/react-query'
import { BookOpen, ChevronUp, Download, PenLine, RefreshCw, ShieldCheck } from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { Figure } from '@/components/app/figure'
import { ctaQuiet, Notice, PageError, SourceLink } from '@/components/app/parts'
import { Centrix, CentrixSays } from '@/components/brand/centrix'
import { Mark } from '@/components/brand/logo'
import { Blocks, Callout } from '@/components/plan/blocks'
import { BalanceChart, ProfitChart } from '@/components/plan/charts'
import { Contents, type Entry } from '@/components/plan/contents'
import { longDate } from '@/components/plan/date'
import { Markdown } from '@/components/plan/markdown'
import { anchor, goTo, useSectionInView } from '@/components/plan/sections'
import { Skeleton } from '@/components/ui/skeleton'
import { RunActionButton } from '@/components/watermelon/run-action-button'
import { api, type BusinessView, type Fact, type Lang, type Plan as PlanData, type PlanSection } from '@/lib/api'
import { scenario, usePlan } from '@/lib/business'
import { compact, money, number, tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { ICONS, SectionHead } from './kit'

const same = (text: string) => text
const gutter = 'px-5 sm:px-12 lg:px-16'

export function factValue(fact: Fact, lang: Lang, fix: (text: string) => string): string {
  if (/^(UZS|so‘m|so'm|сум)$/i.test(fact.unit.trim())) {
    return Math.abs(fact.value) >= 1e6 ? compact(fact.value, lang) : money(fact.value, lang)
  }
  const decimals = Number.isInteger(fact.value) || Math.abs(fact.value) >= 1000 ? 0 : 1
  return `${number(fact.value, decimals)} ${fix(fact.unit)}`
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname
  } catch {
    return url
  }
}

/** Has the server print the plan and saves the PDF. */
export async function downloadPdf(id: string, lang: Lang): Promise<void> {
  const response = await fetch(api.pdfUrl(id, lang))
  if (!response.ok) throw new Error(String(response.status))
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `centrix-plan-${lang}.pdf`
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 4000)
}

/** Prints the PDF on the server and saves it, saying what it is doing meanwhile. */
export function PdfButton({ id, lang, className }: { id: string; lang: Lang; className?: string }) {
  const { t } = useTranslation()
  const download = () => downloadPdf(id, lang)
  return (
    <RunActionButton
      label={t('plan.pdf')}
      steps={[t('report.pdf.step1'), t('report.pdf.step2'), t('report.pdf.step3')]}
      doneLabel={t('report.pdf.done')}
      failedLabel={t('report.pdf.failed')}
      icon={<Download aria-hidden="true" />}
      onRun={download}
      className={className}
    />
  )
}

/** The front of the document: the same cover as the printed PDF. */
function Cover({ plan, view, fix, small = false }: { plan: PlanData; view: BusinessView; fix: (text: string) => string; small?: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const expected = scenario(view, 'expected')
  const funding = view.results.model.funding
  const hasLoan = funding.loan_amount > 0
  const profit = hasLoan ? expected.profit_after_loan : expected.profit_before_loan
  const big = small ? 'text-[1.5rem]' : 'text-[1.9rem]'

  return (
    <header className="relative overflow-hidden">
      <div
        aria-hidden="true"
        className="dotgrid pointer-events-none absolute inset-y-0 right-0 w-2/3 [mask-image:radial-gradient(90%_80%_at_100%_30%,#000_20%,transparent_75%)]"
      />
      <svg viewBox="0 0 120 120" aria-hidden="true" className="pointer-events-none absolute -right-[12%] top-6 w-[58%] max-w-[24rem] sm:-right-[6%] sm:w-[42%]">
        <circle cx="60" cy="60" r="46" fill="none" stroke="#0d1b2a" strokeWidth="1.2" />
        <circle cx="60" cy="60" r="30" fill="none" stroke="#1463ff" strokeWidth="1.2" strokeDasharray="2 4" />
        <circle cx="60" cy="60" r="12" fill="#1463ff" />
        <circle cx="60" cy="60" r="4" fill="#0d1b2a" />
      </svg>

      <div className={cn(gutter, 'relative', small ? 'pb-10 pt-6' : 'pb-12 pt-7 sm:pb-16 sm:pt-10')}>
        <p className="flex items-center gap-2">
          <Mark className="size-7" />
          <span className="font-heading text-[1.2rem] font-semibold lowercase leading-none tracking-[-0.05em] text-ink">centrix</span>
        </p>
        <div className={cn('max-w-[30rem]', small ? 'mt-14' : 'mt-24 sm:mt-32')}>
          <p className="text-[0.95rem] font-semibold text-brand-ink">{fix(plan.title)}</p>
          <h3
            className={cn(
              'mt-3 font-semibold leading-[1.02] tracking-[-0.045em] text-ink',
              small ? 'text-[clamp(2rem,4.5vw,2.9rem)]' : 'text-[clamp(2.4rem,6vw,3.9rem)]',
            )}
          >
            {fix(plan.business_type)}
          </h3>
          {plan.place && <p className="mt-4 text-[1.05rem] text-quiet">{fix(plan.place)}</p>}
        </div>
      </div>

      <div className="relative bg-ink text-white">
        <div aria-hidden="true" className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:linear-gradient(to_left,#000,transparent_70%)]" />
        <div className={cn(gutter, 'relative', small ? 'py-7' : 'py-9 sm:py-11')}>
          <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-[1fr_1fr_1.15fr]">
            <CoverFigure label={t('plan.cover.cost')}>
              <Figure value={funding.startup_total} lang={lang} className={cn('figure font-semibold', big)} />
            </CoverFigure>
            <CoverFigure label={t('plan.cover.loan')}>
              {hasLoan ? (
                <Figure value={funding.loan_amount} lang={lang} className={cn('figure font-semibold', big)} />
              ) : (
                <span className="text-[1.05rem] font-medium text-white/70">{t('plan.cover.noLoan')}</span>
              )}
            </CoverFigure>
            <CoverFigure
              label={profit < 0 ? t('plan.cover.loss') : t('plan.cover.profit')}
              note={hasLoan ? t('plan.cover.afterLoan') : t('plan.cover.expected')}
            >
              <Figure
                value={Math.abs(profit)}
                lang={lang}
                className={cn('figure font-semibold', big, profit < 0 ? 'text-pomegranate-bright' : 'text-brand')}
              />
            </CoverFigure>
          </dl>
          {!small && (
            <div className="mt-8 flex flex-col gap-3 border-t border-white/15 pt-5 text-[0.84rem] text-white/65 sm:flex-row sm:justify-between sm:gap-10">
              <p>
                <span className="font-semibold text-white">{longDate(plan.date, t)}</span>
                <br />
                {t('plan.cover.madeBy')}
              </p>
              <p className="max-w-[26rem] sm:text-right">{t('plan.checked')}</p>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}

function CoverFigure({ label, note, children }: { label: string; note?: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[0.84rem] text-white/62">{label}</dt>
      <dd className="mt-2 leading-none">{children}</dd>
      {note && <dd className="mt-2 text-[0.76rem] text-white/55">{note}</dd>}
    </div>
  )
}

function SectionTitle({ id, number: n, children }: { id: string; number: number | null; children: ReactNode }) {
  return (
    <h3
      id={id}
      data-heading
      tabIndex={-1}
      className="flex items-baseline gap-3 border-t-2 border-ink pt-4 text-[1.4rem] font-semibold leading-tight text-ink outline-none sm:gap-4 sm:text-[1.55rem]"
    >
      <span className="num shrink-0 font-heading text-brand-ink sm:w-10" aria-hidden={n === null}>
        {n ?? ''}
      </span>
      <span>{children}</span>
    </h3>
  )
}

const CHARTS: Record<string, { after: number; Chart: (props: { view: BusinessView }) => ReactNode }> = {
  finance: { after: 0, Chart: ProfitChart },
  loan: { after: 1, Chart: BalanceChart },
}

function DocSection({ section, fix, view }: { section: PlanSection; fix: (text: string) => string; view: BusinessView }) {
  const { t } = useTranslation()
  const narrative = section.narrative
  const titleId = `${anchor(section.id)}-title`
  const chart = CHARTS[section.id]
  const blocks = section.blocks
  return (
    <section id={anchor(section.id)} aria-labelledby={titleId} className={cn(gutter, 'scroll-mt-24 pb-14')}>
      <SectionTitle id={titleId} number={section.number}>
        {fix(section.title)}
      </SectionTitle>
      <div className="mt-6 sm:pl-14">
        {narrative && (
          <div className="mb-9">
            {narrative.stale && (
              <div className="mb-5">
                <Callout level="warning">{t('plan.stale.section')}</Callout>
              </div>
            )}
            <Markdown text={narrative.markdown} fix={fix} className="max-w-[66ch] text-[1.03rem] leading-[1.75] text-ink/90" />
            {narrative.author === 'owner' && (
              <p className="mt-3 flex items-center gap-1.5 text-[0.82rem] text-quiet">
                <PenLine className="size-3.5" aria-hidden="true" />
                {t('plan.byOwner')}
              </p>
            )}
          </div>
        )}
        {chart && blocks.length > chart.after ? (
          <div className="space-y-8">
            <Blocks blocks={blocks.slice(0, chart.after + 1)} fix={fix} />
            <chart.Chart view={view} />
            {blocks.length > chart.after + 1 && <Blocks blocks={blocks.slice(chart.after + 1)} fix={fix} />}
          </div>
        ) : (
          <Blocks blocks={blocks} fix={fix} />
        )}
      </div>
    </section>
  )
}

/** The whole document, unfolded, with its contents beside it on wide screens. */
function Reader({ plan, view, entries, fix, onClose }: { plan: PlanData; view: BusinessView; entries: Entry[]; fix: (text: string) => string; onClose: () => void }) {
  const { t } = useTranslation()
  const lang = useLang()
  const current = useSectionInView(entries.map((entry) => entry.id))
  return (
    <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_15rem] xl:gap-10">
      <article aria-label={t('plan.doc.label')} className="relative min-w-0 overflow-hidden rounded-[22px] border border-line bg-white shadow-window">
        <Cover plan={plan} view={view} fix={fix} />
        <div className={cn(gutter, 'py-10 xl:hidden')}>
          <p className="mb-4 font-heading text-[1.3rem] font-semibold text-ink">{t('plan.contents')}</p>
          <Contents entries={entries} current={null} label={t('plan.contents.label')} />
        </div>
        <div className="pt-2 xl:pt-10">
          {plan.sections.map((section) => (
            <DocSection key={section.id} section={section} fix={fix} view={view} />
          ))}
        </div>
        {plan.facts.length > 0 && (
          <section id={anchor('sources')} aria-labelledby="plan-sources-title" className={cn(gutter, 'scroll-mt-24 pb-12')}>
            <SectionTitle id="plan-sources-title" number={null}>
              {t('plan.sources.title')}
            </SectionTitle>
            <div className="mt-4 sm:pl-14">
              <p className="mb-5 text-[0.95rem] text-quiet">{t('plan.sources.lead')}</p>
              <ol className="border-t-[1.5px] border-ink">
                {plan.facts.map((fact, index) => {
                  const site = hostOf(fact.source_url)
                  const name = fix(fact.source_title ?? site)
                  return (
                    <li key={index} className="grid gap-x-6 gap-y-1 border-b border-line py-3.5 sm:grid-cols-[minmax(0,1fr)_auto]">
                      <span className="text-[0.95rem] text-ink">{fix(fact.label)}</span>
                      <span className="num text-[0.98rem] font-semibold text-ink sm:text-right">{factValue(fact, lang, fix)}</span>
                      <span className="min-w-0 break-words text-[0.85rem] sm:col-span-2">
                        <SourceLink href={fact.source_url}>
                          {name}
                          {name.includes(site) ? '' : ` · ${site}`}
                        </SourceLink>
                      </span>
                    </li>
                  )
                })}
              </ol>
            </div>
          </section>
        )}
        <footer className={cn(gutter, 'pb-8')}>
          <div className="flex items-center gap-3 border-t border-line pt-4 text-[0.8rem] text-quiet">
            <Mark className="size-5" />
            <span>{t('plan.end')}</span>
            <span className="ml-auto">{longDate(plan.date, t)}</span>
          </div>
        </footer>
      </article>
      <aside className="hidden xl:block">
        <div className="sticky top-20 space-y-5">
          <div>
            <p className="mb-3 pl-4 font-heading text-[0.95rem] font-semibold text-ink">{t('plan.contents')}</p>
            <Contents entries={entries} current={current} label={t('plan.contents.label')} />
          </div>
          <div className="space-y-2 pl-4">
            <PdfButton id={plan.business_id} lang={lang} className="h-11 w-full px-4 text-[0.86rem]" />
            <button type="button" onClick={onClose} className={cn(ctaQuiet, 'h-11 w-full text-[0.86rem]')}>
              <ChevronUp className="size-4" aria-hidden="true" />
              {t('report.plan.fold')}
            </button>
          </div>
        </div>
      </aside>
    </div>
  )
}

export function PlanSection({ view, number: n }: { view: BusinessView; number: number }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = view.business.id
  const plan = usePlan(id)
  const navigate = useNavigate()
  const fix = lang === 'uz' ? tidy : same
  const [open, setOpen] = useState(false)
  const run = useQuery({ queryKey: ['plan-run', id], queryFn: () => api.latestRun(id) })
  const write = useMutation({
    mutationFn: () => api.startRun(id, lang),
    onSuccess: () => navigate(`/b/${id}/run`),
  })

  const data = plan.data
  const entries = useMemo<Entry[]>(
    () =>
      data
        ? [
            ...data.sections.map((s) => ({ id: s.id, number: s.number, title: fix(s.title) })),
            ...(data.facts.length ? [{ id: 'sources', number: null, title: t('plan.sources.title') }] : []),
          ]
        : [],
    [data, fix, t],
  )

  const head = (
    <SectionHead
      number={n}
      icon={<ICONS.FileText />}
      kicker={t('report.nav.plan')}
      title={t('plan.title')}
      lead={data ? t('plan.lead', { n: data.sections.length }) : undefined}
      actions={<PdfButton id={id} lang={lang} />}
    />
  )
  if (plan.isError) return <>{head}<PageError onRetry={() => void plan.refetch()} /></>
  if (!data) return <>{head}<Skeleton className="h-96 rounded-[22px]" /></>

  const running = run.data?.run?.status === 'running'
  const written = data.sections.some((s) => s.narrative)
  const stale = data.sections.filter((s) => s.narrative?.stale).map((s) => s.number)
  const openAt = (section: string) => {
    setOpen(true)
    requestAnimationFrame(() => requestAnimationFrame(() => goTo(section, false)))
  }

  return (
    <>
      {head}

      <div className="mb-6 space-y-3 empty:hidden">
        {running && (
          <Notice level="info">
            {t('plan.running')}{' '}
            <Link to={`/b/${id}/run`} className="font-medium text-brand-ink underline underline-offset-4">
              {t('plan.watch')}
            </Link>
          </Notice>
        )}
        {!running && stale.length > 0 && (
          <div className="flex flex-col gap-4 rounded-2xl bg-gold-wash px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[0.95rem] leading-relaxed text-ink">
              <b className="mr-1 font-semibold text-gold-ink">{t('plan.attention')}.</b>
              {t('plan.stale.some', { n: stale.join(', ') })}
            </p>
            <button type="button" onClick={() => write.mutate()} disabled={write.isPending} className={cn(ctaQuiet, 'h-11 shrink-0')}>
              <RefreshCw className={cn('size-4', write.isPending && 'animate-spin')} aria-hidden="true" />
              {write.isPending ? t('plan.write.busy') : t('plan.rewrite')}
            </button>
          </div>
        )}
        {!running && !written && (
          <div className="flex flex-col gap-5 rounded-[20px] border border-line bg-white p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
            <div className="flex items-start gap-3 sm:gap-4">
              <Centrix mood="write" size={60} className="shrink-0" />
              <CentrixSays tail="left" className="min-w-0 bg-cloud shadow-none">
                <p className="font-heading text-[1.02rem] font-semibold text-ink">{t('plan.write.title')}</p>
                <p className="mt-1 max-w-[52ch] text-[0.95rem] leading-relaxed text-quiet">{t('plan.write.text')}</p>
              </CentrixSays>
            </div>
            <button
              type="button"
              onClick={() => write.mutate()}
              disabled={write.isPending}
              className="inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-full bg-ink px-6 font-heading text-[0.9rem] font-semibold text-white transition-colors hover:bg-ink-soft disabled:opacity-60"
            >
              <PenLine className="size-[1.05rem]" aria-hidden="true" />
              {write.isPending ? t('plan.write.busy') : t('plan.write.button')}
            </button>
          </div>
        )}
        {write.isError && <Notice level="danger">{t('plan.write.failed')}</Notice>}
      </div>

      {open ? (
        <Reader plan={data} view={view} entries={entries} fix={fix} onClose={() => setOpen(false)} />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          {/* The cover, with the next sheets peeking out beneath it. */}
          <button
            type="button"
            onClick={() => setOpen(true)}
            aria-label={t('report.plan.read')}
            className="group relative block w-full pb-4 text-left"
          >
            <span aria-hidden="true" className="absolute inset-x-6 bottom-0 top-6 rounded-[22px] border border-line bg-white/60" />
            <span aria-hidden="true" className="absolute inset-x-3 bottom-2 top-3 rounded-[22px] border border-line bg-white" />
            <span className="relative block overflow-hidden rounded-[22px] border border-line bg-white shadow-window transition-transform duration-300 group-hover:-translate-y-1">
              <Cover plan={data} view={view} fix={fix} small />
            </span>
          </button>

          <div className="rounded-[22px] border border-line bg-white p-5 sm:p-6">
            <p className="flex items-start gap-2 text-[0.9rem] leading-snug text-ink">
              <ShieldCheck className="mt-px size-[1.1rem] shrink-0 text-profit" aria-hidden="true" />
              {t('plan.checked')}
            </p>
            <p className="mt-5 font-heading text-[1rem] font-semibold text-ink">{t('plan.contents')}</p>
            <ol className="mt-2">
              {entries.map((entry) => (
                <li key={entry.id}>
                  <button
                    type="button"
                    onClick={() => openAt(entry.id)}
                    className="flex w-full items-baseline gap-3 border-b border-line py-2 text-left text-[0.9rem] text-ink transition-colors last:border-b-0 hover:text-brand-ink"
                  >
                    <span className="num w-5 shrink-0 text-right text-quiet">{entry.number ?? ''}</span>
                    <span className="min-w-0 flex-1">{entry.title}</span>
                  </button>
                </li>
              ))}
            </ol>
            <button type="button" onClick={() => setOpen(true)} className={cn(ctaQuiet, 'mt-5 w-full')}>
              <BookOpen className="size-4.5" aria-hidden="true" />
              {t('report.plan.read')}
            </button>
          </div>
        </div>
      )}
    </>
  )
}
