// The way in: Personal or Business. A person gives their monthly salary; a business says how it
// works (self-employed, sole trader, LLC) or that it does not exist yet, and then Mizon offers to
// help open one. Then the data: a sample, a statement, or nothing yet. With data the review runs
// first; with none the app opens on its main screen. The last workspace is remembered here.

import { ArrowLeft, ArrowRight, Briefcase, Calculator, Check, FileUp, Mic, PenLine, Rocket, Sparkles, Store, UserRound, Wallet } from 'lucide-react'
import { AnimatePresence, motion, MotionConfig } from 'motion/react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { Logo } from '@/components/brand/logo'
import { Mizon, MizonSays, type MizonMood } from '@/components/brand/mizon'
import { Landing, type Track } from '@/components/start/landing'
import { Orb } from '@/components/workspace/kit'
import { LanguageSwitch } from '@/components/start/language'
import { number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { forgetWorkspace, lastWorkspace, rememberWorkspace } from '@/lib/last'
import { cn } from '@/lib/utils'

type Who = 'personal' | 'business'
type Step = 'who' | 'salary' | 'biz' | 'open' | 'data'
type Source = 'sample' | 'upload' | 'empty'
type Regime = 'self_employed' | 'yatt' | 'llc'

const REGIMES: { id: Regime; icon: React.ReactNode }[] = [
  { id: 'self_employed', icon: <Calculator className="size-5" /> },
  { id: 'yatt', icon: <Mic className="size-5" /> },
  { id: 'llc', icon: <Store className="size-5" /> },
]
const SALARIES = [4_000_000, 6_000_000, 9_000_000, 14_500_000]

async function post<T>(path: string, body: unknown, form = false): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: 'POST',
    headers: form ? undefined : { 'Content-Type': 'application/json' },
    body: form ? (body as FormData) : JSON.stringify(body),
  })
  if (!response.ok) throw new Error(String(response.status))
  return (await response.json()) as T
}

/** A big choice: an icon, a title, one line. */
function Choice({
  active,
  onClick,
  icon,
  title,
  hint,
  tone = 'brand',
}: {
  active?: boolean
  onClick: () => void
  icon: React.ReactNode
  title: string
  hint: string
  tone?: 'brand' | 'violet'
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'group flex w-full items-center gap-4 rounded-[1.3rem] border p-4 text-left transition-colors sm:p-5',
        active ? 'border-ink bg-brand-wash' : 'border-line bg-white hover:border-ink/35',
      )}
    >
      <span
        className={cn(
          'grid size-12 shrink-0 place-items-center rounded-2xl [&_svg]:size-6',
          tone === 'brand' ? 'bg-brand text-on-brand' : 'bg-violet-wash text-violet-ink',
        )}
      >
        {icon}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-[1.1rem] leading-tight font-semibold text-ink">{title}</span>
        <span className="mt-1 block text-[0.9rem] leading-snug text-quiet">{hint}</span>
      </span>
      <span
        aria-hidden="true"
        className={cn(
          'grid size-8 shrink-0 place-items-center rounded-full transition-colors',
          active ? 'bg-ink text-white' : 'bg-cloud text-quiet group-hover:bg-ink group-hover:text-white',
        )}
      >
        {active ? <Check className="size-4" /> : <ArrowRight className="size-4" />}
      </span>
    </button>
  )
}

/** One of the two ways in, as a big card with a small picture of what is behind it. */
function Way({ kind, title, hint, onClick }: { kind: Who; title: string; hint: string; onClick: () => void }) {
  const { t } = useTranslation()
  const personal = kind === 'personal'
  return (
    <motion.button
      type="button"
      onClick={onClick}
      whileHover={{ y: -4 }}
      whileTap={{ scale: 0.98 }}
      transition={{ type: 'spring', stiffness: 380, damping: 26 }}
      className={cn(
        'group relative flex min-h-[15.5rem] w-full flex-col overflow-hidden rounded-[1.8rem] p-5 text-left text-white sm:min-h-[19rem] sm:p-6',
        personal ? 'hero-blue shadow-[0_30px_60px_-30px_color-mix(in_srgb,var(--brand-strong)_80%,transparent)]' : 'bg-ink shadow-[0_30px_60px_-30px_rgb(7_17_28/0.8)]',
      )}
    >
      {!personal && (
        <>
          <span aria-hidden="true" className="pointer-events-none absolute -right-16 -bottom-24 size-72 rounded-full bg-[radial-gradient(circle,color-mix(in_srgb,var(--brand-bright)_45%,transparent),transparent_65%)]" />
          <span aria-hidden="true" className="pointer-events-none absolute -top-12 -left-12 size-52 rounded-full bg-[radial-gradient(circle,rgb(167_139_250/0.32),transparent_65%)]" />
        </>
      )}
      {personal && <span aria-hidden="true" className="pointer-events-none absolute -top-16 -right-12 size-56 rounded-full border border-white/15" />}

      <span className="relative flex items-center justify-between">
        <span className="grid size-11 place-items-center rounded-2xl bg-white/15 backdrop-blur [&_svg]:size-5.5">{personal ? <UserRound /> : <Briefcase />}</span>
        <span className="grid size-10 place-items-center rounded-full bg-white text-ink transition-transform group-hover:translate-x-0.5" aria-hidden="true">
          <ArrowRight className="size-4.5" />
        </span>
      </span>

      {/* The picture: a person's month, or the voice accountant and the months of a business. */}
      <span aria-hidden="true" className="relative mt-5 mb-5 flex flex-1 items-center">
        {personal ? (
          <span className="w-full max-w-[17rem] rounded-[1.1rem] bg-white/12 p-3.5 ring-1 ring-white/15 backdrop-blur-sm">
            <span className="block text-[0.68rem] text-white/70">{t('ws.month.left_to_spend')}</span>
            <span className="figure mt-0.5 block text-[1.5rem] leading-none font-semibold">2 670 000</span>
            <span className="mt-3 flex h-2 gap-[3px] overflow-hidden rounded-full">
              {[['#16a34a', 24], ['#f97316', 14], ['#1463ff', 10], ['#7c5cff', 7], ['rgb(255 255 255 / 0.25)', 45]].map(([color, grow]) => (
                <span key={String(color)} className="h-full rounded-full" style={{ background: String(color), flexGrow: Number(grow) }} />
              ))}
            </span>
          </span>
        ) : (
          <span className="flex w-full items-end justify-between gap-4">
            <span className="flex h-20 items-end gap-1.5">
              {[38, 55, 44, 70, 62, 88].map((h, i) => (
                <span key={i} className={cn('w-3.5 rounded-t-[5px] rounded-b-[2px]', i === 5 ? 'bg-brand' : 'bg-white/20')} style={{ height: `${h}%` }} />
              ))}
            </span>
            <Orb size={70} />
          </span>
        )}
      </span>

      <span className="relative">
        <span className="block text-[1.45rem] leading-tight font-semibold tracking-[-0.02em]">{title}</span>
        <span className="mt-1 block text-[0.9rem] leading-snug text-white/70">{hint}</span>
      </span>
    </motion.button>
  )
}

export default function Home() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const [step, setStep] = useState<Step>('who')
  const [who, setWho] = useState<Who>('personal')
  const [salary, setSalary] = useState('')
  const [regime, setRegime] = useState<Regime>('yatt')
  const [source, setSource] = useState<Source>('sample')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [last, setLast] = useState(lastWorkspace)
  const input = useRef<HTMLInputElement>(null)

  const salaryValue = Number(salary.replace(/\D/g, '')) || 0
  const persona = who === 'personal' ? 'sardor' : regime === 'self_employed' ? 'aziza' : 'shirin'
  const back: Partial<Record<Step, Step>> = { salary: 'who', biz: 'who', open: 'biz', data: who === 'personal' ? 'salary' : 'biz' }

  let mood: MizonMood = 'idle'
  let line = t(`home.say.${step}`)
  if (busy) {
    mood = 'read'
    line = t('home.say.starting')
  } else if (step === 'data' && source === 'upload' && file) {
    mood = 'happy'
    line = t('home.say.file', { name: file.name })
  } else if (step === 'salary' && salaryValue) mood = 'count'
  else if (step === 'open') mood = 'search'
  else if (step === 'biz') mood = 'count'

  const start = async () => {
    if (source === 'upload' && !file) return input.current?.click()
    setBusy(true)
    setError('')
    try {
      const profile = who === 'personal' ? { salary: salaryValue } : { regime }
      const sample = source === 'sample'
      const { id } = await post<{ id: string }>('/workspaces', {
        kind: who,
        language: lang,
        persona: sample ? persona : undefined,
        profile,
      })
      if (source === 'upload' && file) {
        const form = new FormData()
        form.append('file', file)
        try {
          await post(`/workspaces/${id}/statement?lang=${lang}`, form, true)
        } catch {
          setError(t('home.unreadable'))
          setBusy(false)
          return
        }
      }
      rememberWorkspace({ id, kind: who })
      // With data the review comes first; with none, the app's main screen.
      if (source === 'empty') navigate(who === 'personal' ? `/w/${id}` : `/w/${id}/ledger`)
      else navigate(`/w/${id}/run`)
    } catch {
      setError(t('home.failed'))
      setBusy(false)
    }
  }

  const pick = (track: Track) => {
    if (track === 'personal') {
      setWho('personal')
      setStep('salary')
    } else if (track === 'open') {
      setWho('business')
      setStep('open')
    } else {
      setWho('business')
      setRegime(track === 'tax' ? 'self_employed' : 'yatt')
      setStep('data')
    }
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const stepView = (() => {
    switch (step) {
      case 'who':
        return (
          <div className="grid gap-3 sm:grid-cols-2 sm:gap-4">
            <Way
              kind="personal"
              onClick={() => {
                setWho('personal')
                setStep('salary')
              }}
              title={t('home.who.personal')}
              hint={t('home.who.personal.hint')}
            />
            <Way
              kind="business"
              onClick={() => {
                setWho('business')
                setStep('biz')
              }}
              title={t('home.who.business')}
              hint={t('home.who.business.hint')}
            />
          </div>
        )
      case 'salary':
        return (
          <form
            onSubmit={(event) => {
              event.preventDefault()
              if (salaryValue > 0) setStep('data')
            }}
          >
            <label className="block">
              <span className="text-[0.9rem] font-medium text-quiet">{t('home.salary.label')}</span>
              <span className="mt-2 flex items-center gap-2 rounded-[1.1rem] border border-line bg-white px-4 focus-within:border-ink/50">
                <Wallet className="size-5 shrink-0 text-quiet" aria-hidden="true" />
                <input
                  autoFocus
                  inputMode="numeric"
                  value={salary}
                  onChange={(event) => {
                    const digits = event.target.value.replace(/\D/g, '').slice(0, 11)
                    setSalary(digits ? number(Number(digits)) : '')
                  }}
                  placeholder="6 000 000"
                  className="figure h-15 min-w-0 flex-1 bg-transparent text-[1.6rem] font-semibold text-ink placeholder:text-line focus:outline-none"
                />
                <span className="shrink-0 text-[1rem] font-medium text-quiet">{t('home.salary.unit')}</span>
              </span>
            </label>
            <div className="mt-3 flex flex-wrap gap-2">
              {SALARIES.map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setSalary(number(value))}
                  className={cn(
                    'figure rounded-full border px-3.5 py-1.5 text-[0.9rem] font-medium transition-colors',
                    salaryValue === value ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink hover:border-ink/40',
                  )}
                >
                  {number(value)}
                </button>
              ))}
            </div>
            <p className="mt-3 text-[0.84rem] text-quiet">{t('home.salary.hint')}</p>
            <button
              type="submit"
              disabled={!salaryValue}
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-full bg-brand py-3.5 text-[1rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover disabled:opacity-40 sm:w-auto sm:px-7"
            >
              {t('home.next')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </button>
          </form>
        )
      case 'biz':
        return (
          <div className="grid gap-3">
            {REGIMES.map((item) => (
              <Choice
                key={item.id}
                onClick={() => {
                  setRegime(item.id)
                  setStep('data')
                }}
                icon={item.icon}
                title={t(`home.regime.${item.id}`)}
                hint={t(`home.biz.${item.id}`)}
              />
            ))}
            <Choice onClick={() => setStep('open')} icon={<Rocket />} title={t('home.biz.none')} hint={t('home.biz.none.hint')} tone="violet" />
          </div>
        )
      case 'open':
        return (
          <div className="rounded-[1.3rem] border border-line bg-white p-5 sm:p-6">
            <span className="grid size-12 place-items-center rounded-2xl bg-violet-wash text-violet-ink">
              <Rocket className="size-6" aria-hidden="true" />
            </span>
            <h3 className="mt-4 text-[1.25rem] leading-tight font-semibold text-ink">{t('home.open.title')}</h3>
            <p className="mt-2 max-w-[52ch] text-[0.98rem] leading-relaxed text-quiet">{t('home.opening.text')}</p>
            <button
              type="button"
              onClick={() => navigate('/open')}
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-full bg-brand py-3.5 text-[1rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover sm:w-auto sm:px-7"
            >
              {t('home.go.opening')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </button>
          </div>
        )
      case 'data':
        return (
          <div>
            <div className="grid gap-3">
              <Choice
                active={source === 'sample'}
                onClick={() => setSource('sample')}
                icon={<Wallet />}
                title={t('home.src.sample')}
                hint={t(`home.src.sample.${who === 'business' && regime === 'self_employed' ? 'self_employed' : who}`)}
              />
              <Choice
                active={source === 'upload'}
                onClick={() => {
                  setSource('upload')
                  if (!file) input.current?.click()
                }}
                icon={<FileUp />}
                title={t('home.src.upload')}
                hint={file ? file.name : t('home.src.upload.hint')}
              />
              <Choice
                active={source === 'empty'}
                onClick={() => setSource('empty')}
                icon={<PenLine />}
                title={t('home.src.empty')}
                hint={t(`home.src.empty.${who}`)}
                tone="violet"
              />
              <input
                ref={input}
                type="file"
                accept=".csv,.xlsx,.xls,.pdf"
                className="sr-only"
                tabIndex={-1}
                aria-label={t('home.src.upload.pick')}
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null)
                  setSource('upload')
                }}
              />
            </div>
            {source === 'sample' && who === 'personal' && <p className="mt-3 text-[0.84rem] text-quiet">{t('home.src.sample.salary')}</p>}
            {source === 'upload' && (
              <p className="mt-3 text-[0.84rem] text-quiet">
                {t('home.src.files')}{' '}
                {(['csv', 'xlsx'] as const).map((format) => (
                  <a
                    key={format}
                    href={`/api/money/samples/${persona}-statement.${format}`}
                    download
                    className="ml-1.5 font-semibold text-ink underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
                  >
                    {format.toUpperCase()}
                  </a>
                ))}
              </p>
            )}
            {error && (
              <p role="alert" className="mt-3 text-[0.9rem] font-medium text-loss">
                {error}
              </p>
            )}
            <button
              type="button"
              onClick={() => void start()}
              disabled={busy}
              className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-full bg-brand py-3.5 text-[1rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover disabled:opacity-60 sm:w-auto sm:px-7"
            >
              {t(source === 'empty' ? 'home.go.open_app' : 'home.go.review')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </button>
          </div>
        )
    }
  })()

  return (
    <MotionConfig reducedMotion="user">
      <div className="mesh-soft flex min-h-dvh flex-col overflow-x-clip">
        <a href="#main" className="skip-link">
          {t('common.skip')}
        </a>
        <header className="sticky top-0 z-40 bg-[#f4f6fb]/70 backdrop-blur-md">
          <div className="mx-auto flex max-w-[64rem] items-center justify-between gap-4 px-4 py-3.5 sm:px-8">
            <Link to="/" aria-label="Mizon" className="rounded-full">
              <Logo />
            </Link>
            <LanguageSwitch size="sm" />
          </div>
        </header>

        <main
          id="main"
          className={cn(
            'mx-auto grid w-full max-w-[64rem] gap-x-10 gap-y-5 px-4 pt-4 sm:px-8 sm:pt-8 lg:grid-cols-[minmax(0,1fr)_17rem] lg:pt-12',
            step === 'who' ? 'pb-6 sm:pb-8' : 'flex-1 pb-14',
          )}
        >
          <div className="min-w-0">
            {last && step === 'who' && (
              <div className="mb-5 flex flex-wrap items-center gap-3 rounded-[1.1rem] border border-line bg-white p-3 pl-4 shadow-card">
                <p className="min-w-0 flex-1 text-[0.92rem] text-ink">{t(`home.last.${last.kind}`)}</p>
                <button
                  type="button"
                  onClick={() => navigate(`/w/${last.id}`)}
                  className="inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 text-[0.9rem] font-semibold text-white hover:bg-ink-soft"
                >
                  {t('home.last.open')}
                  <ArrowRight className="size-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    forgetWorkspace()
                    setLast(null)
                  }}
                  className="rounded-full px-3 py-2 text-[0.86rem] font-medium text-quiet hover:text-ink"
                >
                  {t('home.last.new')}
                </button>
              </div>
            )}

            {step === 'who' && (
              <div className="pt-2 sm:pt-4">
                <span className="inline-flex items-center gap-2 rounded-full border border-line bg-white/80 py-1 pr-3 pl-1 text-[0.8rem] font-medium text-ink shadow-card backdrop-blur">
                  <span className="grid size-6 place-items-center rounded-full bg-brand text-on-brand">
                    <Sparkles className="size-3.5" aria-hidden="true" />
                  </span>
                  {t('home.land.badge')}
                </span>
                <h1 className="mt-4 max-w-[36rem] text-[clamp(2.2rem,5.6vw,3.7rem)] leading-[1.02] font-semibold tracking-[-0.04em] text-balance text-ink">
                  {t('home.land.title.a')} <span className="text-brand-strong">{t('home.land.title.b')}</span>
                </h1>
                <p className="mt-4 max-w-[30rem] text-[1.02rem] leading-relaxed text-quiet sm:text-[1.08rem]">{t('home.land.lead')}</p>
                <div className="mt-8 flex items-center gap-3">
                  <Mizon mood={mood} size={44} look="up" className="shrink-0 lg:hidden" />
                  <h2 className="text-[1.05rem] font-semibold text-ink">{t('home.q.who')}</h2>
                </div>
              </div>
            )}

            <div className={cn('flex items-end gap-2 lg:hidden', step === 'who' && 'hidden')}>
              <Mizon mood={mood} size={72} look="up" className="-mb-1 shrink-0" />
              <MizonSays tail="left" className="mb-5 text-[0.92rem]">
                <span aria-live="polite">{line}</span>
              </MizonSays>
            </div>

            <div className={cn('mt-2 flex items-center gap-3 lg:mt-0', step === 'who' && 'hidden')}>
              {back[step] && (
                <button
                  type="button"
                  onClick={() => setStep(back[step]!)}
                  aria-label={t('home.back')}
                  title={t('home.back')}
                  className="grid size-10 shrink-0 place-items-center rounded-full border border-line bg-white text-ink hover:border-ink/40"
                >
                  <ArrowLeft className="size-4.5" aria-hidden="true" />
                </button>
              )}
              <h1 className="text-[clamp(1.6rem,3.6vw,2.4rem)] leading-[1.08] font-semibold tracking-[-0.03em] text-ink">{t(`home.q.${step}`)}</h1>
            </div>

            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={step}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -8 }}
                transition={{ duration: 0.18 }}
                className={step === 'who' ? 'mt-4' : 'mt-5'}
              >
                {stepView}
              </motion.div>
            </AnimatePresence>
          </div>

          <div className="relative hidden flex-col items-center justify-start pt-6 lg:flex">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={line}
                initial={{ opacity: 0, y: 6, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2 }}
                className="mb-3 max-w-[16rem]"
              >
                <MizonSays tail="bottom" className="text-[0.96rem]">
                  <span aria-live="polite">{line}</span>
                </MizonSays>
              </motion.div>
            </AnimatePresence>
            <Mizon mood={mood} size={210} look="follow" />
          </div>
        </main>

        {step === 'who' && <Landing onPick={pick} />}

        <footer className="mx-auto flex w-full max-w-[64rem] flex-wrap items-center justify-between gap-4 px-4 pb-8 sm:px-8">
          <p className="text-[0.84rem] text-quiet">{t('home.foot')}</p>
        </footer>
      </div>
    </MotionConfig>
  )
}
