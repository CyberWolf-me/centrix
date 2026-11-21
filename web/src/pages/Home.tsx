// The home page: one prompt-like card, "Whose money shall we look at?", with three paths
// (mine, my business, opening one), Mizon beside it, then the four steps and the three jobs.

import { ArrowRight, Briefcase, Calculator, Check, FileUp, Mic, Rocket, ShieldCheck, Sparkles, UserRound, Wallet } from 'lucide-react'
import { AnimatePresence, motion, MotionConfig } from 'motion/react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { Logo } from '@/components/brand/logo'
import { Mizon, MizonSays, type MizonMood } from '@/components/brand/mizon'
import { LanguageSwitch } from '@/components/start/language'
import { FluidTabs } from '@/components/watermelon/fluid-tabs'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'

type Path = 'personal' | 'business' | 'opening'
type Source = 'sample' | 'upload'

const GOALS = ['save', 'car', 'debts', 'look'] as const
const REGIMES = ['self_employed', 'yatt', 'llc'] as const
const PERSONA: Record<Exclude<Path, 'opening'>, string> = { personal: 'sardor', business: 'shirin' }

async function post<T>(path: string, body: unknown, form = false): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: 'POST',
    headers: form ? undefined : { 'Content-Type': 'application/json' },
    body: form ? (body as FormData) : JSON.stringify(body),
  })
  if (!response.ok) throw new Error(String(response.status))
  return (await response.json()) as T
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'rounded-full border px-3.5 py-1.5 text-[0.9rem] font-medium transition-colors',
        active ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink hover:border-ink/40',
      )}
    >
      {children}
    </button>
  )
}

function SourceTile({
  active,
  onClick,
  icon,
  title,
  hint,
  children,
}: {
  active: boolean
  onClick: () => void
  icon: React.ReactNode
  title: string
  hint: string
  children?: React.ReactNode
}) {
  return (
    <div
      className={cn(
        'relative flex min-w-0 flex-1 items-start gap-3 rounded-[1.1rem] border p-3.5 transition-colors',
        active ? 'border-ink bg-brand-wash' : 'border-line bg-cloud hover:border-ink/30',
      )}
    >
      <span className={cn('grid size-9 shrink-0 place-items-center rounded-full', active ? 'bg-brand text-ink' : 'bg-white text-quiet')}>{icon}</span>
      <span className="min-w-0 flex-1">
        <button type="button" aria-pressed={active} onClick={onClick} className="block text-left after:absolute after:inset-0 after:rounded-[1.1rem]">
          <span className="block text-[0.98rem] font-semibold text-ink">{title}</span>
        </button>
        <span className="mt-0.5 block text-[0.86rem] text-quiet">{hint}</span>
        {children && <span className="relative z-10 mt-2 block">{children}</span>}
      </span>
      <span
        aria-hidden="true"
        className={cn('grid size-5 shrink-0 place-items-center rounded-full border', active ? 'border-ink bg-ink text-white' : 'border-line bg-white text-transparent')}
      >
        <Check className="size-3" />
      </span>
    </div>
  )
}

function SectionHead({ kicker, title }: { kicker: string; title: string }) {
  return (
    <div className="max-w-[44rem]">
      <p className="text-[0.8rem] font-semibold tracking-[0.08em] text-violet-ink uppercase">{kicker}</p>
      <h2 className="mt-2 text-[clamp(1.7rem,3.4vw,2.6rem)] leading-[1.06] font-semibold text-ink">{title}</h2>
    </div>
  )
}

export default function Home() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const [path, setPath] = useState<Path>('personal')
  const [source, setSource] = useState<Source>('sample')
  const [file, setFile] = useState<File | null>(null)
  const [goal, setGoal] = useState<(typeof GOALS)[number]>('save')
  const [regime, setRegime] = useState<(typeof REGIMES)[number]>('yatt')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [hoverGo, setHoverGo] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  let mood: MizonMood = 'idle'
  let line = t(`home.say.${path}`)
  if (busy) {
    mood = 'read'
    line = t('home.say.starting')
  } else if (hoverGo) {
    mood = 'celebrate'
    line = t('home.say.go')
  } else if (path !== 'opening' && source === 'upload' && file) {
    mood = 'happy'
    line = t('home.say.file', { name: file.name })
  } else if (path === 'business') mood = 'count'
  else if (path === 'opening') mood = 'search'

  const go = async () => {
    if (path === 'opening') return navigate('/open')
    if (source === 'upload' && !file) return input.current?.click()
    setBusy(true)
    setError('')
    try {
      const profile = path === 'personal' ? { goal: { kind: goal } } : { regime }
      const sample = source === 'sample'
      const { id } = await post<{ id: string }>('/workspaces', {
        kind: path,
        language: lang,
        persona: sample ? PERSONA[path] : undefined,
        profile,
      })
      if (!sample && file) {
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
      navigate(`/w/${id}/run`)
    } catch {
      setError(t('home.failed'))
      setBusy(false)
    }
  }

  const steps = [1, 2, 3, 4] as const
  const tracks = [
    { id: 'personal', icon: <Wallet className="size-5" /> },
    { id: 'tax', icon: <Calculator className="size-5" /> },
    { id: 'voice', icon: <Mic className="size-5" /> },
  ] as const

  return (
    <MotionConfig reducedMotion="user">
      <div className="dotgrid min-h-dvh overflow-x-clip bg-frost">
        <a href="#main" className="skip-link">
          {t('common.skip')}
        </a>
        <header className="sticky top-0 z-40 bg-frost/70 backdrop-blur-md">
          <div className="mx-auto flex max-w-[76rem] items-center justify-between gap-4 px-4 py-3.5 sm:px-8">
            <Link to="/" aria-label="Mizon" className="rounded-full">
              <Logo />
            </Link>
            <LanguageSwitch size="sm" />
          </div>
        </header>

        <main id="main">
          <section className="relative mx-auto grid max-w-[76rem] gap-x-10 gap-y-6 px-4 pt-6 pb-16 sm:px-8 sm:pt-10 lg:grid-cols-[minmax(0,1fr)_19rem] lg:pt-14">
            <div className="min-w-0">
              <p className="inline-flex items-center gap-2 rounded-full border border-line bg-white/80 py-1 pr-3.5 pl-1.5 text-[0.85rem] font-medium text-ink shadow-card backdrop-blur">
                <span className="grid size-6 place-items-center rounded-full bg-violet-wash text-violet-ink">
                  <Sparkles className="size-3.5" aria-hidden="true" />
                </span>
                {t('home.badge')}
              </p>
              <h1 className="mt-5 text-[clamp(2.1rem,4.9vw,3.9rem)] leading-[1] font-semibold tracking-[-0.045em] text-ink">
                {t('home.title.a')}
                <br />
                <span className="text-brand-strong">{t('home.title.b')}</span>
              </h1>
              <p className="mt-5 max-w-[60ch] text-[1.05rem] leading-relaxed text-quiet sm:text-[1.12rem]">{t('home.lead')}</p>

              <div className="mt-6 flex items-end gap-2 lg:hidden">
                <Mizon mood={mood} size={84} look="up" className="-mb-2 shrink-0" />
                <MizonSays tail="left" className="mb-6 text-[0.95rem]">
                  <span aria-live="polite">{line}</span>
                </MizonSays>
              </div>

              <form
                onSubmit={(event) => {
                  event.preventDefault()
                  void go()
                }}
                className="relative mt-5 rounded-[1.6rem] border border-line bg-white p-2 shadow-window lg:mt-9"
              >
                <div className="px-3 pt-3 pb-2 sm:px-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-[1.15rem] font-semibold text-ink sm:text-[1.25rem]">{t('home.card.q')}</h2>
                    <FluidTabs
                      label={t('home.card.q')}
                      value={path}
                      onChange={(id) => setPath(id as Path)}
                      className="w-full sm:w-auto"
                      tabs={[
                        { id: 'personal', label: t('home.tab.personal'), icon: <UserRound className="size-4" /> },
                        { id: 'business', label: t('home.tab.business'), icon: <Briefcase className="size-4" /> },
                        { id: 'opening', label: t('home.tab.opening'), icon: <Rocket className="size-4" /> },
                      ]}
                    />
                  </div>

                  <AnimatePresence mode="wait" initial={false}>
                    <motion.div
                      key={path}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.18 }}
                      className="mt-4 min-h-[10.5rem]"
                    >
                      {path === 'opening' ? (
                        <p className="max-w-[56ch] pt-2 text-[1rem] leading-relaxed text-quiet">{t('home.opening.text')}</p>
                      ) : (
                        <>
                          <div className="flex flex-col gap-2.5 sm:flex-row">
                            <SourceTile
                              active={source === 'sample'}
                              onClick={() => setSource('sample')}
                              icon={<Wallet className="size-4.5" aria-hidden="true" />}
                              title={t('home.src.sample')}
                              hint={t(`home.src.sample.${path}`)}
                            />
                            <SourceTile
                              active={source === 'upload'}
                              onClick={() => setSource('upload')}
                              icon={<FileUp className="size-4.5" aria-hidden="true" />}
                              title={t('home.src.upload')}
                              hint={file && source === 'upload' ? file.name : t('home.src.upload.hint')}
                            >
                              {source === 'upload' && (
                                <button
                                  type="button"
                                  onClick={() => input.current?.click()}
                                  className="rounded-full border border-line bg-white px-3 py-1 text-[0.82rem] font-semibold text-ink hover:border-ink/40"
                                >
                                  {file ? t('home.src.upload.change') : t('home.src.upload.pick')}
                                </button>
                              )}
                            </SourceTile>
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
                          {source === 'upload' && (
                            <p className="mt-2.5 text-[0.8rem] text-quiet">
                              {t('home.src.files')}{' '}
                              {(['csv', 'xlsx'] as const).map((format) => (
                                <a
                                  key={format}
                                  href={`/api/money/samples/${path === 'personal' ? 'sardor' : 'shirin'}-statement.${format}`}
                                  download
                                  className="ml-1.5 font-semibold text-ink underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
                                >
                                  {format.toUpperCase()}
                                </a>
                              ))}
                            </p>
                          )}
                          <p className="mt-4 text-[0.85rem] font-medium text-quiet">{t(path === 'personal' ? 'home.goal.q' : 'home.regime.q')}</p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {path === 'personal'
                              ? GOALS.map((id) => (
                                  <Chip key={id} active={goal === id} onClick={() => setGoal(id)}>
                                    {t(`home.goal.${id}`)}
                                  </Chip>
                                ))
                              : REGIMES.map((id) => (
                                  <Chip key={id} active={regime === id} onClick={() => setRegime(id)}>
                                    {t(`home.regime.${id}`)}
                                  </Chip>
                                ))}
                          </div>
                        </>
                      )}
                    </motion.div>
                  </AnimatePresence>
                </div>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-[1.2rem] bg-cloud px-3 py-2.5 sm:px-4">
                  <p className="text-[0.85rem] text-quiet" role={error ? 'alert' : undefined}>
                    {error ? <span className="font-medium text-loss">{error}</span> : t('home.note')}
                  </p>
                  <button
                    type="submit"
                    disabled={busy}
                    onPointerEnter={() => setHoverGo(true)}
                    onPointerLeave={() => setHoverGo(false)}
                    className="inline-flex items-center gap-2 rounded-full bg-brand py-2.5 pr-2.5 pl-5 text-[1rem] font-semibold text-ink shadow-cta transition-colors hover:bg-brand-hover disabled:opacity-60"
                  >
                    {t(path === 'opening' ? 'home.go.opening' : 'home.go.review')}
                    <span className="grid size-7 place-items-center rounded-full bg-ink text-white">
                      <ArrowRight className="size-4" aria-hidden="true" />
                    </span>
                  </button>
                </div>
              </form>
            </div>

            <div className="relative hidden flex-col items-center justify-center lg:flex">
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={line}
                  initial={{ opacity: 0, y: 6, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.2 }}
                  className="mb-3 max-w-[17rem]"
                >
                  <MizonSays tail="bottom" className="text-[0.98rem]">
                    <span aria-live="polite">{line}</span>
                  </MizonSays>
                </motion.div>
              </AnimatePresence>
              <Mizon mood={mood} size={236} look="follow" />
            </div>
          </section>

          <section className="mx-auto max-w-[76rem] px-4 pb-20 sm:px-8">
            <SectionHead kicker={t('home.steps.kicker')} title={t('home.steps.title')} />
            <ol className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {steps.map((n) => (
                <li
                  key={n}
                  className={cn(
                    'relative rounded-[1.25rem] border p-5 shadow-card',
                    n === 4 ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink',
                  )}
                >
                  <span
                    className={cn(
                      'figure grid size-9 place-items-center rounded-full text-[1rem] font-semibold',
                      n === 4 ? 'bg-brand text-ink' : 'bg-violet-wash text-violet-ink',
                    )}
                  >
                    {n}
                  </span>
                  <h3 className="mt-4 text-[1.2rem] font-semibold">{t(`home.step.${n}`)}</h3>
                  <p className={cn('mt-1.5 text-[0.95rem] leading-relaxed', n === 4 ? 'text-white/75' : 'text-quiet')}>{t(`home.step.${n}.text`)}</p>
                  {n === 4 && (
                    <p className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-[0.8rem] font-semibold text-brand">
                      <ShieldCheck className="size-3.5" aria-hidden="true" />
                      {t('home.step.4.tag')}
                    </p>
                  )}
                </li>
              ))}
            </ol>
          </section>

          <section className="mx-auto max-w-[76rem] px-4 pb-20 sm:px-8">
            <SectionHead kicker={t('home.tracks.kicker')} title={t('home.tracks.title')} />
            <ul className="mt-8 grid gap-3 lg:grid-cols-3">
              {tracks.map((track) => (
                <li key={track.id} className="rounded-[1.25rem] border border-line bg-white p-6 shadow-card">
                  <span className="grid size-10 place-items-center rounded-full bg-brand-wash text-brand-ink">{track.icon}</span>
                  <h3 className="mt-4 text-[1.2rem] font-semibold text-ink">{t(`home.track.${track.id}`)}</h3>
                  <ul className="mt-3 space-y-2">
                    {[1, 2, 3].map((n) => (
                      <li key={n} className="flex gap-2.5 text-[0.95rem] leading-snug text-quiet">
                        <Check className="mt-0.5 size-4 shrink-0 text-brand-strong" aria-hidden="true" />
                        {t(`home.track.${track.id}.${n}`)}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
            <ul className="mt-3 grid gap-3 rounded-[1.25rem] border border-line bg-cloud p-5 sm:grid-cols-3">
              {[1, 2, 3].map((n) => (
                <li key={n} className="flex items-start gap-2.5 text-[0.92rem] font-medium text-ink">
                  <ShieldCheck className="mt-0.5 size-4 shrink-0 text-violet-ink" aria-hidden="true" />
                  {t(`home.trust.${n}`)}
                </li>
              ))}
            </ul>
          </section>
        </main>

        <footer className="mx-auto flex max-w-[76rem] flex-wrap items-center justify-between gap-4 px-4 pb-10 sm:px-8">
          <div className="flex items-center gap-3">
            <Logo />
            <p className="text-[0.85rem] text-quiet">{t('home.foot')}</p>
          </div>
          <LanguageSwitch size="sm" />
        </footer>
      </div>
    </MotionConfig>
  )
}
