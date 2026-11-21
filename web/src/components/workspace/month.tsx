// The personal main screen, like a pocket money app: this month's spending against the salary,
// what is left and per day, where it went, Mizon's suggestions and the latest entries. A + button
// adds an expense or an income by hand (or by voice on the ledger), and a statement can be added.

import { useMutation } from '@tanstack/react-query'
import { ArrowRight, FileUp, Mic, Pencil, Plus } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { call, json } from '@/lib/api'
import { money, number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { moneyApi, type MonthView } from '@/lib/money'
import { cn } from '@/lib/utils'
import { categoryName, useRefreshWorkspace, useWorkspaceData, waiting, type WorkspaceData } from '@/lib/workspace'
import { viewPath } from './nav'
import { Card, Empty, ProposalRow } from './parts'
import { Transactions } from './spending'

const MONTHS: Record<'uz' | 'ru' | 'en', string[]> = {
  uz: ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'],
  ru: ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
}
const EXPENSE = ['groceries', 'cafes', 'transport', 'delivery', 'subscriptions', 'mobile_internet', 'utilities', 'housing', 'health', 'education', 'clothes', 'entertainment', 'family', 'other']
const INCOME = ['salary', 'other_income', 'transfer_in']
// Bar colours for the categories, in order of size.
const TONES = ['bg-brand', 'bg-violet', 'bg-[#0e9f9a]', 'bg-[#f59e0b]', 'bg-[#e11d74]', 'bg-ink/40']

function today(): string {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

/** Spent against the salary as a ring; what is left in the middle. */
function MonthRing({ month }: { month: MonthView }) {
  const { t } = useTranslation()
  const still = useReducedMotion()
  const radius = 52
  const round = 2 * Math.PI * radius
  const share = month.income ? Math.min(1, month.spent / month.income) : 0
  const over = month.left < 0
  return (
    <div className="relative mx-auto grid size-44 shrink-0 place-items-center sm:mx-0">
      <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="60" cy="60" r={radius} fill="none" stroke="rgb(255 255 255 / 0.12)" strokeWidth="10" />
        <motion.circle
          cx="60"
          cy="60"
          r={radius}
          fill="none"
          stroke={over ? '#ff6b8a' : 'var(--brand-bright)'}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={round}
          initial={{ strokeDashoffset: still ? round * (1 - share) : round }}
          animate={{ strokeDashoffset: round * (1 - share) }}
          transition={{ duration: 1.1, ease: [0.2, 0.8, 0.2, 1] }}
        />
      </svg>
      <p className="px-4 text-center">
        <span className="block text-[0.72rem] font-medium text-white/60">{t(over ? 'ws.month.over' : 'ws.month.left')}</span>
        <span className="figure mt-1 block text-[1.45rem] leading-none font-semibold text-white">{number(Math.abs(month.left))}</span>
        <span className="mt-1 block text-[0.72rem] text-white/60">{t('home.salary.unit')}</span>
      </p>
    </div>
  )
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
          className="figure h-9 w-36 rounded-full border border-white/20 bg-white/10 px-3 text-[0.95rem] text-white focus:outline-none"
        />
        <button type="submit" disabled={!digits || save.isPending} className="rounded-full bg-brand px-3 py-1.5 text-[0.84rem] font-semibold text-on-brand disabled:opacity-50">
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
      className="group inline-flex items-center gap-1.5 text-left"
    >
      <span className="figure text-[1.05rem] font-semibold text-white">{money(month.income, lang)}</span>
      <Pencil className="size-3.5 text-white/50 group-hover:text-white" aria-hidden="true" />
      <span className="sr-only">{t('ws.month.salary.edit')}</span>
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
      <SheetContent side="bottom" className="mx-auto max-h-[92dvh] w-full max-w-lg gap-0 overflow-y-auto rounded-t-[1.6rem] border-line bg-white p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
        <SheetTitle className="text-[1.15rem] font-semibold text-ink">{t('ws.month.add')}</SheetTitle>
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
          <label className="mt-4 flex items-center gap-2 rounded-[1.1rem] border border-line px-4 focus-within:border-ink/50">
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
              className={cn('figure h-15 min-w-0 flex-1 bg-transparent text-[1.8rem] font-semibold placeholder:text-line focus:outline-none', kind === 'income' ? 'text-profit' : 'text-ink')}
            />
            <span className="shrink-0 text-quiet">{t('home.salary.unit')}</span>
          </label>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {list.map((item) => (
              <button
                key={item}
                type="button"
                aria-pressed={category === item}
                onClick={() => setCategory(item)}
                className={cn(
                  'rounded-full border px-3 py-1.5 text-[0.84rem] font-medium transition-colors',
                  category === item ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink hover:border-ink/40',
                )}
              >
                {categoryName(workspace, item)}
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
              className="h-11 w-full rounded-full border border-line px-4 text-[0.95rem] text-ink placeholder:text-quiet focus:border-ink/40 focus:outline-none"
            />
          </label>
          {save.isError && (
            <p role="alert" className="mt-2 text-[0.86rem] text-loss">
              {t('ws.ledger.failed')}
            </p>
          )}
          <div className="mt-4 flex items-center gap-2">
            <Link
              to={viewPath(id, 'ledger')}
              onClick={() => onOpenChange(false)}
              aria-label={t('ws.month.voice')}
              title={t('ws.month.voice')}
              className="grid size-12 shrink-0 place-items-center rounded-full bg-ink text-brand-bright hover:bg-ink-soft"
            >
              <Mic className="size-5" aria-hidden="true" />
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

export default function Month() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  const month = workspace.month
  const open = waiting(workspace.proposals)
  const [adding, setAdding] = useState(false)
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

  const name = month ? MONTHS[lang][Number(month.month.slice(5, 7)) - 1] : ''
  const ahead = month ? month.spent > month.pace : false

  return (
    <>
      <div className="space-y-4">
        {month && (
          <Card tone="ink" className="relative overflow-hidden">
            <div className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(110%_90%_at_100%_0%,#000_5%,transparent_70%)]" />
            <div className="relative flex flex-wrap items-center gap-x-8 gap-y-5">
              <MonthRing month={month} />
              <div className="min-w-0 flex-1 basis-60">
                <p className="text-[0.72rem] font-semibold tracking-[0.14em] text-white/55 uppercase">{name}</p>
                <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-4">
                  <div>
                    <dt className="text-[0.78rem] text-white/60">{t(month.income_source === 'stated' ? 'ws.month.salary' : 'ws.month.income')}</dt>
                    <dd className="mt-1">
                      <SalaryEdit workspace={workspace} month={month} />
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[0.78rem] text-white/60">{t('ws.month.spent')}</dt>
                    <dd className="figure mt-1 text-[1.05rem] font-semibold text-white">{money(month.spent, lang)}</dd>
                  </div>
                  <div>
                    <dt className="text-[0.78rem] text-white/60">{t('ws.month.per_day')}</dt>
                    <dd className="figure mt-1 text-[1.05rem] font-semibold text-white">{money(month.per_day, lang)}</dd>
                  </div>
                  <div>
                    <dt className="text-[0.78rem] text-white/60">{t('ws.month.days_left')}</dt>
                    <dd className="figure mt-1 text-[1.05rem] font-semibold text-white">{number(month.days_left)}</dd>
                  </div>
                </dl>
                <p
                  className={cn(
                    'mt-4 inline-flex rounded-full px-3 py-1 text-[0.8rem] font-semibold',
                    ahead ? 'bg-[#ff6b8a]/20 text-[#ffb3c4]' : 'bg-brand-bright/20 text-[#b9d3ff]',
                  )}
                >
                  {t(ahead ? 'ws.month.pace.ahead' : 'ws.month.pace.ok')}
                </p>
              </div>
            </div>
          </Card>
        )}

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setAdding(true)}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-brand px-5 py-3 text-[0.98rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover sm:flex-none"
          >
            <Plus className="size-5" aria-hidden="true" />
            {t('ws.month.add')}
          </button>
          <button
            type="button"
            onClick={() => file.current?.click()}
            disabled={upload.isPending}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-full border border-line bg-white px-5 py-3 text-[0.98rem] font-semibold whitespace-nowrap text-ink transition-colors hover:border-ink/40 disabled:opacity-60 sm:flex-none"
          >
            <FileUp className="size-5" aria-hidden="true" />
            {t(upload.isPending ? 'ws.month.importing' : 'ws.month.import')}
          </button>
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
        </div>
        {imported && (
          <p role="status" className={cn('text-[0.88rem] font-medium', imported === 'done' ? 'text-profit' : 'text-loss')}>
            {t(imported === 'done' ? 'ws.month.imported' : 'home.unreadable')}
          </p>
        )}

        <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-2">
          <Card title={t('ws.month.where')}>
            {month && month.by_category.length ? (
              <ul className="space-y-3">
                {month.by_category.slice(0, 6).map((row, index) => (
                  <li key={row.category}>
                    <div className="flex items-baseline justify-between gap-3 text-[0.92rem]">
                      <span className="flex min-w-0 items-center gap-2 text-ink">
                        <span className={cn('size-2.5 shrink-0 rounded-full', TONES[Math.min(index, TONES.length - 1)])} aria-hidden="true" />
                        <span className="truncate">{row.name}</span>
                      </span>
                      <span className="figure shrink-0 font-semibold text-ink">{money(row.total, lang)}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-cloud" aria-hidden="true">
                      <div className={cn('h-full rounded-full', TONES[Math.min(index, TONES.length - 1)])} style={{ width: `${Math.max(2, row.share * 100)}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>{t('ws.month.none')}</Empty>
            )}
          </Card>

          <Card
            title={t('ws.over.proposals')}
            action={
              workspace.proposals.length > 0 ? (
                <Link to={viewPath(id, 'actions')} className="shrink-0 rounded-full px-2.5 py-1 text-[0.84rem] font-medium text-ink hover:bg-frost">
                  {t('ws.over.proposals.all')}
                </Link>
              ) : undefined
            }
          >
            {open.length ? (
              <ul className="space-y-2">
                {open.slice(0, 3).map((proposal) => (
                  <li key={proposal.id}>
                    <ProposalRow proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} />
                  </li>
                ))}
              </ul>
            ) : workspace.summary?.rows ? (
              <Empty>{t('ws.over.proposals.none')}</Empty>
            ) : (
              <Empty>{t('ws.month.review.later')}</Empty>
            )}
            {(workspace.summary?.rows ?? 0) > 0 && (
              <Link
                to={`/w/${id}/run`}
                className="group mt-3 inline-flex items-center gap-1.5 text-[0.88rem] font-semibold text-brand-ink hover:text-ink"
              >
                {t('ws.month.review')}
                <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            )}
          </Card>
        </div>

        <Transactions workspace={workspace} title={t('ws.month.recent')} />
      </div>

      <AddSheet workspace={workspace} open={adding} onOpenChange={setAdding} />
    </>
  )
}
