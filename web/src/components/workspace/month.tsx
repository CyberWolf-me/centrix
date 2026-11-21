// The personal main screen, like a pocket money app: a dark card with what is left of the
// salary this month and a ruler of how much of it is spent, four action tiles, Centrix's
// suggestions as cards, spending by day, where it went, and the latest entries. "Add" takes an
// expense or an income by hand (or by voice on the ledger); a statement can be imported.

import { useMutation } from '@tanstack/react-query'
import { ArrowRight, FileUp, Mic, Pencil, Plus, Sparkles, TrendingDown, TrendingUp } from 'lucide-react'
import { motion } from 'motion/react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { call, json } from '@/lib/api'
import { compact, compactParts, money, number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { moneyApi, type MonthView } from '@/lib/money'
import { cn } from '@/lib/utils'
import { categoryName, profileName, useRefreshWorkspace, useWorkspaceData, waiting, type WorkspaceData } from '@/lib/workspace'
import { BigMoney, CategoryBadge, DayBars, InsightCard, lookOf, Orb } from './kit'
import { viewPath } from './nav'
import { Transactions } from './spending'

const MONTHS: Record<'uz' | 'ru' | 'en', string[]> = {
  uz: ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'],
  ru: ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
}
const EXPENSE = ['groceries', 'cafes', 'transport', 'delivery', 'subscriptions', 'mobile_internet', 'utilities', 'housing', 'health', 'education', 'clothes', 'entertainment', 'family', 'other']
const INCOME = ['salary', 'other_income', 'transfer_in']

function today(): string {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

function greeting(): 'morning' | 'day' | 'evening' {
  const hour = new Date().getHours()
  return hour < 12 ? 'morning' : hour < 18 ? 'day' : 'evening'
}

function SalaryEdit({ workspace, month }: { workspace: WorkspaceData; month: MonthView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState('')
  const save = useMutation({
    mutationFn: (salary: number) => call(`/workspaces/${id}/profile`, json('PATCH', { salary })),
    onSuccess: () => {
      setEditing(false)
      refresh()
    },
  })
  const digits = Number(value.replace(/\D/g, '')) || 0
  if (editing)
    return (
      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (digits) save.mutate(digits)
        }}
        className="flex items-center gap-2"
      >
        <input
          autoFocus
          inputMode="numeric"
          value={value}
          aria-label={t('ws.month.salary')}
          onChange={(event) => {
            const raw = event.target.value.replace(/\D/g, '').slice(0, 11)
            setValue(raw ? number(Number(raw)) : '')
          }}
          className="figure h-9 w-36 rounded-full border border-white/30 bg-white/15 px-3 text-[0.95rem] text-white focus:outline-none"
        />
        <button type="submit" disabled={!digits || save.isPending} className="rounded-full bg-white px-3 py-1.5 text-[0.84rem] font-semibold text-brand-ink disabled:opacity-50">
          {t('ws.month.save')}
        </button>
      </form>
    )
  return (
    <button
      type="button"
      onClick={() => {
        setValue(month.income ? number(month.income) : '')
        setEditing(true)
      }}
      className="group inline-flex items-center gap-1.5 rounded-full text-left text-[0.92rem] text-white/80 hover:text-white"
    >
      <span>{t(month.income_source === 'stated' ? 'ws.month.of_salary' : 'ws.month.of_income', { amount: money(month.income, lang) })}</span>
      <Pencil className="size-3.5 opacity-60 group-hover:opacity-100" aria-hidden="true" />
      <span className="sr-only">{t('ws.month.salary.edit')}</span>
    </button>
  )
}

const TICKS = 48

/** The month card: dark, with one accent. What is left of the salary as one figure; a ruler of
 * ticks, lit for the share already spent, with a taller tick where an even pace would be today;
 * and a strip of figures along the bottom edge. */
function Hero({ workspace, month }: { workspace: WorkspaceData; month: MonthView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const over = month.left < 0
  const ahead = month.spent > month.pace
  const name = MONTHS[lang][Number(month.month.slice(5, 7)) - 1]
  const share = (value: number) => (month.income ? Math.min(1, Math.max(0, value / month.income)) : 0)
  const lit = Math.round(share(month.spent) * TICKS)
  const today = month.income > 0 && !over ? Math.min(TICKS - 1, Math.round(share(month.pace) * TICKS)) : -1
  const spent = compactParts(month.spent, lang)
  const change = month.before && month.before > 0 ? Math.round(((month.spent - month.before) / month.before) * 100) : null
  const TrendIcon = change !== null && change > 0 ? TrendingUp : TrendingDown
  const stats: { label: string; text: string; unit: string; icon?: React.ReactNode }[] = [
    { label: t('ws.month.per_day'), ...compactParts(month.per_day, lang) },
    { label: t('ws.month.days_left'), text: number(month.days_left), unit: '' },
  ]
  if (change !== null)
    stats.push({
      label: t('ws.month.vs_last.short'),
      text: `${Math.abs(change)}%`,
      unit: '',
      icon: <TrendIcon className={cn('size-4', change > 0 ? 'text-[#ff9aab]' : 'text-[#6ee7a8]')} aria-hidden="true" />,
    })
  return (
    <section className="relative overflow-hidden rounded-[28px] bg-ink text-white shadow-[0_30px_60px_-30px_rgb(13_27_42/0.7)] ring-1 ring-white/10 ring-inset">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_55%_at_100%_0%,color-mix(in_srgb,var(--brand)_42%,transparent),transparent_70%),radial-gradient(60%_50%_at_0%_100%,color-mix(in_srgb,var(--brand)_14%,transparent),transparent_70%)]"
      />
      <div className="relative p-5 pb-4 sm:p-6 sm:pb-5">
        <div className="flex items-center justify-between gap-3">
          <p className="text-[0.86rem] font-medium text-white/60">{t(over ? 'ws.month.over' : 'ws.month.left_to_spend')}</p>
          <span className="rounded-full px-3 py-1 text-[0.78rem] font-semibold text-white/85 ring-1 ring-white/20 ring-inset">{name}</span>
        </div>
        <p className="mt-3 text-[clamp(2.8rem,12vw,3.8rem)] leading-[0.95] font-semibold tracking-[-0.035em]">
          {over && '−'}
          <BigMoney value={Math.abs(month.left)} className="gap-2" unitClass="text-[0.36em] tracking-normal opacity-55" />
        </p>
        <div className="mt-2.5 opacity-80">
          <SalaryEdit workspace={workspace} month={month} />
        </div>

        <div className="mt-6 flex h-9 items-end justify-between" aria-hidden="true">
          {Array.from({ length: TICKS }, (_, i) => (
            <motion.span
              key={i}
              initial={{ scaleY: 0.3, opacity: 0 }}
              animate={{ scaleY: 1, opacity: 1 }}
              transition={{ duration: 0.3, delay: i * 0.012, ease: 'easeOut' }}
              className={cn(
                'w-[3px] origin-bottom rounded-full',
                i === today ? 'h-9 bg-white' : 'h-6',
                i !== today && (i < lit ? (over ? 'bg-[#ff6b81]' : 'bg-brand') : 'bg-white/15'),
              )}
            />
          ))}
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
          <p className="text-[0.86rem] text-white/60">
            {t('ws.month.spent')}{' '}
            <span className="figure font-semibold text-white">
              {spent.text} {spent.unit}
            </span>
          </p>
          <span
            className={cn(
              'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.76rem] font-semibold',
              ahead ? 'bg-[#ff6b81]/15 text-[#ffb3c0]' : 'bg-white/10 text-white',
            )}
          >
            <span className={cn('size-1.5 rounded-full', ahead ? 'bg-[#ff6b81]' : 'bg-[#4ade80]')} />
            {t(ahead ? 'ws.month.pace.ahead' : 'ws.month.pace.ok')}
          </span>
        </div>
      </div>

      <dl className={cn('relative grid divide-x divide-white/10 border-t border-white/10 bg-white/[0.04]', stats.length === 3 ? 'grid-cols-3' : 'grid-cols-2')}>
        {stats.map((item) => (
          <div key={item.label} className="min-w-0 px-3.5 py-3 sm:px-5">
            <dt className="truncate text-[0.72rem] text-white/55">{item.label}</dt>
            <dd className="mt-1 flex flex-wrap items-baseline gap-x-1">
              <span className="figure inline-flex items-center gap-1 text-[1.15rem] leading-tight font-semibold">
                {item.icon}
                {item.text}
              </span>
              {item.unit && <span className="text-[0.7rem] text-white/55">{item.unit}</span>}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function QuickAction({ label, onClick, to, children, primary }: { label: string; onClick?: () => void; to?: string; children: React.ReactNode; primary?: boolean }) {
  const face = (
    <>
      <span
        className={cn(
          'grid size-11 place-items-center rounded-[14px] transition-transform group-hover:-translate-y-0.5 group-active:scale-95 [&_svg]:size-[1.35rem]',
          primary ? 'bg-ink text-white' : 'bg-brand-wash text-brand-ink',
        )}
      >
        {children}
      </span>
      <span className="max-w-full truncate text-[0.78rem] font-medium text-ink">{label}</span>
    </>
  )
  const style = 'group flex min-w-0 flex-col items-center gap-2 rounded-[20px] border border-line/70 bg-white px-1 py-3.5 shadow-card transition-colors hover:border-ink/20'
  return to ? (
    <Link to={to} className={style}>
      {face}
    </Link>
  ) : (
    <button type="button" onClick={onClick} className={style}>
      {face}
    </button>
  )
}

/** Add an expense or an income by hand. */
function AddSheet({ workspace, open, onOpenChange }: { workspace: WorkspaceData; open: boolean; onOpenChange: (open: boolean) => void }) {
  const { t } = useTranslation()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  const [kind, setKind] = useState<'expense' | 'income'>('expense')
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState('groceries')
  const [what, setWhat] = useState('')
  const value = Number(amount.replace(/\D/g, '')) || 0
  const list = kind === 'expense' ? EXPENSE : INCOME
  const save = useMutation({
    mutationFn: () =>
      call(`/workspaces/${id}/entries/confirm`, json('POST', { entries: [{ kind, amount: value, category, what, counterparty: what, channel: 'card', date: today(), source: 'manual' }] })),
    onSuccess: () => {
      setAmount('')
      setWhat('')
      onOpenChange(false)
      refresh()
    },
  })
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto max-h-[92dvh] w-full max-w-lg gap-0 overflow-y-auto rounded-t-[1.8rem] border-line bg-white p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
        <span aria-hidden="true" className="mx-auto mb-3 block h-1.5 w-10 rounded-full bg-line" />
        <SheetTitle className="text-center text-[1.1rem] font-semibold text-ink">{t('ws.month.add')}</SheetTitle>
        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (value) save.mutate()
          }}
          className="mt-4"
        >
          <div className="grid grid-cols-2 gap-1 rounded-full bg-cloud p-1" role="group" aria-label={t('ws.month.add')}>
            {(['expense', 'income'] as const).map((item) => (
              <button
                key={item}
                type="button"
                aria-pressed={kind === item}
                onClick={() => {
                  setKind(item)
                  setCategory(item === 'expense' ? 'groceries' : 'salary')
                }}
                className={cn('rounded-full py-2 text-[0.92rem] font-semibold transition-colors', kind === item ? 'bg-white text-ink shadow-card' : 'text-quiet')}
              >
                {t(`ws.entry.${item}`)}
              </button>
            ))}
          </div>
          <label className="mt-5 flex items-baseline justify-center gap-2">
            <span className="sr-only">{t('ws.month.amount')}</span>
            <input
              autoFocus
              inputMode="numeric"
              value={amount}
              onChange={(event) => {
                const raw = event.target.value.replace(/\D/g, '').slice(0, 11)
                setAmount(raw ? number(Number(raw)) : '')
              }}
              placeholder="0"
              size={Math.max(2, amount.length)}
              className={cn('figure max-w-full bg-transparent text-center text-[2.6rem] font-semibold placeholder:text-line focus:outline-none', kind === 'income' ? 'text-profit' : 'text-ink')}
            />
            <span className="shrink-0 text-[1rem] text-quiet">{t('home.salary.unit')}</span>
          </label>
          <div className="mt-4 grid grid-cols-4 gap-2 sm:grid-cols-5">
            {list.map((item) => (
              <button
                key={item}
                type="button"
                aria-pressed={category === item}
                onClick={() => setCategory(item)}
                className={cn(
                  'flex min-w-0 flex-col items-center gap-1 rounded-[16px] border p-2 transition-colors',
                  category === item ? 'border-ink bg-cloud' : 'border-transparent hover:bg-cloud',
                )}
              >
                <CategoryBadge category={item} size={38} />
                <span className="w-full truncate text-center text-[0.72rem] font-medium text-ink">{categoryName(workspace, item)}</span>
              </button>
            ))}
          </div>
          <label className="mt-3 block">
            <span className="sr-only">{t('ws.month.note')}</span>
            <input
              value={what}
              maxLength={80}
              onChange={(event) => setWhat(event.target.value)}
              placeholder={t('ws.month.note')}
              className="h-11 w-full rounded-full border border-line bg-cloud px-4 text-[0.95rem] text-ink placeholder:text-quiet focus:border-ink/40 focus:outline-none"
            />
          </label>
          {save.isError && (
            <p role="alert" className="mt-2 text-[0.86rem] text-loss">
              {t('ws.ledger.failed')}
            </p>
          )}
          <div className="mt-4 flex items-center gap-2">
            <Link to={viewPath(id, 'ledger')} onClick={() => onOpenChange(false)} aria-label={t('ws.month.voice')} title={t('ws.month.voice')} className="shrink-0">
              <Orb size={48} />
            </Link>
            <button
              type="submit"
              disabled={!value || save.isPending}
              className="h-12 flex-1 rounded-full bg-brand text-[1rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover disabled:opacity-40"
            >
              {t('ws.month.save')}
            </button>
          </div>
        </form>
      </SheetContent>
    </Sheet>
  )
}

/** Two tiles: the category that took most, and the day that cost most. */
function Highlights({ month }: { month: MonthView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const top = month.by_category[0]
  const peak = month.daily.reduce((best, d) => (d.spent > best.spent ? d : best), month.daily[0])
  const monthName = MONTHS[lang][Number(month.month.slice(5, 7)) - 1]
  return (
    <div className="grid grid-cols-2 gap-3">
      {top && (
        <div className="min-w-0 rounded-[22px] border border-line/70 bg-white p-4 shadow-card">
          <CategoryBadge category={top.category} size={36} />
          <p className="mt-3 text-[0.76rem] text-quiet">{t('ws.month.top')}</p>
          <p className="truncate text-[0.95rem] font-semibold text-ink">{top.name}</p>
          <p className="figure text-[0.86rem] text-quiet">{compact(top.total, lang)}</p>
        </div>
      )}
      {peak && peak.spent > 0 && (
        <div className="min-w-0 rounded-[22px] bg-ink p-4 text-white shadow-card">
          <span className="grid size-9 place-items-center rounded-[30%] bg-white/10 text-[0.95rem] font-semibold">{Number(peak.day.slice(8, 10))}</span>
          <p className="mt-3 text-[0.76rem] text-white/60">{t('ws.month.peak')}</p>
          <p className="truncate text-[0.95rem] font-semibold">
            {Number(peak.day.slice(8, 10))} {monthName.toLowerCase()}
          </p>
          <p className="figure text-[0.86rem] text-white/70">{compact(peak.spent, lang)}</p>
        </div>
      )}
    </div>
  )
}

function Panel({ title, action, children, className }: { title: string; action?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn('rounded-[24px] border border-line/70 bg-white p-4 shadow-card sm:p-5', className)}>
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="text-[1.02rem] font-semibold text-ink">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  )
}

export default function Month() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  const month = workspace.month
  const open = waiting(workspace.proposals)
  const name = profileName(workspace)
  const [params, setParams] = useSearchParams()
  const [addOpen, setAddOpen] = useState(false)
  // The + in the phone's bottom bar comes here with ?add=1; closing the sheet drops it.
  const adding = addOpen || params.has('add')
  const setAdding = (open: boolean) => {
    setAddOpen(open)
    if (!open && params.has('add')) setParams({}, { replace: true })
  }
  const [imported, setImported] = useState<'done' | 'failed' | null>(null)
  const file = useRef<HTMLInputElement>(null)
  const upload = useMutation({
    mutationFn: (picked: File) => moneyApi.uploadStatement(id, picked, lang),
    onSuccess: () => {
      setImported('done')
      refresh()
    },
    onError: () => setImported('failed'),
  })
  const rows = workspace.summary?.rows ?? 0
  const average = month && month.daily.length ? Math.round(month.spent / month.daily.length) : 0

  return (
    <>
      <header className="mb-4 flex items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="text-[0.86rem] text-quiet">{t(`ws.hello.${greeting()}`)}</p>
          <h1 className="truncate text-[1.6rem] leading-tight font-semibold tracking-[-0.02em] text-ink sm:text-[1.9rem]">{name || t('ws.hello.you')}</h1>
        </div>
      </header>

      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          {month && <Hero workspace={workspace} month={month} />}

          <div className="grid grid-cols-4 gap-2.5">
            <QuickAction label={t('ws.month.add')} onClick={() => setAdding(true)} primary>
              <Plus />
            </QuickAction>
            <QuickAction label={t(upload.isPending ? 'ws.month.importing' : 'ws.month.import')} onClick={() => file.current?.click()}>
              <FileUp />
            </QuickAction>
            <QuickAction label={t('ws.month.say')} to={viewPath(id, 'ledger')}>
              <Mic />
            </QuickAction>
            <QuickAction label={t('ws.month.review.short')} to={`/w/${id}/run`}>
              <Sparkles />
            </QuickAction>
          </div>
          <input
            ref={file}
            type="file"
            accept=".csv,.xlsx,.xls,.pdf"
            className="sr-only"
            tabIndex={-1}
            aria-label={t('ws.month.import')}
            onChange={(event) => {
              const picked = event.target.files?.[0]
              event.target.value = ''
              setImported(null)
              if (picked) upload.mutate(picked)
            }}
          />
          {imported && (
            <p role="status" className={cn('px-1 text-[0.88rem] font-medium', imported === 'done' ? 'text-profit' : 'text-loss')}>
              {t(imported === 'done' ? 'ws.month.imported' : 'home.unreadable')}
            </p>
          )}

          {month && month.daily.length > 0 && (
            <Panel
              title={t('ws.month.by_day')}
              action={
                <span className="text-[0.8rem] text-quiet">
                  {t('ws.month.average')} <span className="figure font-semibold text-ink">{money(average, lang)}</span>
                </span>
              }
            >
              <DayBars days={month.daily} height={110} />
            </Panel>
          )}

          {month && month.spent > 0 && <Highlights month={month} />}
        </div>

        <div className="space-y-4">
          <Panel
            title={t('ws.over.proposals')}
            action={
              workspace.proposals.length > 0 ? (
                <Link to={viewPath(id, 'actions')} className="shrink-0 rounded-full px-2.5 py-1 text-[0.84rem] font-medium text-brand-ink hover:bg-brand-wash">
                  {t('ws.over.proposals.all')}
                </Link>
              ) : undefined
            }
          >
            {open.length ? (
              <div className="-mx-1 flex snap-x gap-3 overflow-x-auto px-1 pb-1 @4xl:grid @4xl:grid-cols-2 @4xl:overflow-visible">
                {open.slice(0, 4).map((proposal) => (
                  <InsightCard key={proposal.id} proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} className="w-[15.5rem] shrink-0 snap-start @4xl:w-auto" />
                ))}
              </div>
            ) : (
              <div className="flex items-center gap-4 rounded-[18px] bg-cloud p-4">
                <Orb size={46} />
                <p className="min-w-0 flex-1 text-[0.9rem] text-quiet">{t(rows ? 'ws.over.proposals.none' : 'ws.month.review.later')}</p>
                {rows > 0 && (
                  <Link to={`/w/${id}/run`} className="inline-flex shrink-0 items-center gap-1 rounded-full bg-ink px-3.5 py-2 text-[0.84rem] font-semibold text-white">
                    {t('ws.month.review.short')}
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Link>
                )}
              </div>
            )}
          </Panel>

          <Panel title={t('ws.month.where')}>
            {month && month.by_category.length ? (
              <ul className="space-y-1">
                {month.by_category.slice(0, 7).map((row) => {
                  const look = lookOf(row.category)
                  return (
                    <li key={row.category} className="flex items-center gap-3 rounded-[16px] px-1 py-2">
                      <CategoryBadge category={row.category} size={42} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-baseline justify-between gap-3">
                          <span className="truncate text-[0.95rem] font-medium text-ink">{row.name}</span>
                          <span className="figure shrink-0 text-[0.95rem] font-semibold text-ink">{money(row.total, lang)}</span>
                        </div>
                        <div className="mt-1.5 flex items-center gap-2">
                          <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-cloud">
                            <span className="block h-full rounded-full" style={{ width: `${Math.max(3, row.share * 100)}%`, background: look.color }} />
                          </span>
                          <span className="figure w-10 shrink-0 text-right text-[0.76rem] text-quiet">{Math.round(row.share * 100)}%</span>
                        </div>
                      </div>
                    </li>
                  )
                })}
              </ul>
            ) : (
              <p className="rounded-[18px] bg-cloud p-4 text-[0.9rem] text-quiet">{t('ws.month.none')}</p>
            )}
          </Panel>
        </div>
      </div>

      <div className="mt-4">
        <Transactions workspace={workspace} title={t('ws.month.recent')} />
      </div>

      <AddSheet workspace={workspace} open={adding} onOpenChange={setAdding} />
    </>
  )
}
