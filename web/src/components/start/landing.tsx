// The landing below the two ways in: how Mizon works in four steps (the jury's chain), the four
// things it does (each one a shortcut into the way in), and where its figures come from.

import { ArrowUpRight, BadgeCheck, Calculator, Check, Globe2, Landmark, Lightbulb, Mic, Rocket, ScanText, Scale, ShieldCheck, Undo2, Wallet } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { BlurFade } from '@/components/ui/blur-fade'
import { cn } from '@/lib/utils'

export type Track = 'personal' | 'tax' | 'voice' | 'open'

const CHAIN = [
  { key: 'analysis', Icon: ScanText },
  { key: 'understanding', Icon: Lightbulb },
  { key: 'decision', Icon: Scale },
  { key: 'action', Icon: ShieldCheck },
] as const

const TRACKS: { key: Track; Icon: typeof Wallet; from: string; to: string }[] = [
  { key: 'personal', Icon: Wallet, from: 'var(--brand)', to: 'var(--brand-bright)' },
  { key: 'tax', Icon: Calculator, from: '#c2185b', to: '#f0477e' },
  { key: 'voice', Icon: Mic, from: '#5b3fe0', to: '#a08bff' },
  { key: 'open', Icon: Rocket, from: '#0a7a76', to: '#2dd4bf' },
]

const TRUST = [
  { key: 'banks', Icon: Landmark },
  { key: 'rules', Icon: BadgeCheck },
  { key: 'yes', Icon: Check },
  { key: 'undo', Icon: Undo2 },
  { key: 'langs', Icon: Globe2 },
] as const

function Kicker({ children }: { children: React.ReactNode }) {
  return <p className="text-[0.74rem] font-semibold tracking-[0.14em] text-brand-ink uppercase">{children}</p>
}

/** Four steps on one line; a light runs along it, step to step. */
function Chain() {
  const { t } = useTranslation()
  const still = useReducedMotion()
  return (
    <section aria-labelledby="chain-title" className="relative">
      <Kicker>{t('home.land.chain.kicker')}</Kicker>
      <h2 id="chain-title" className="mt-2 max-w-[34rem] text-[clamp(1.4rem,3vw,2rem)] leading-tight font-semibold tracking-[-0.025em] text-ink">
        {t('home.land.chain.title')}
      </h2>
      <div className="relative mt-7">
        {/* The line behind the steps, and the light moving along it. */}
        <div aria-hidden="true" className="absolute top-7 right-[12%] left-[12%] hidden h-px bg-line md:block">
          {!still && (
            <motion.span
              className="absolute top-1/2 block h-[3px] w-24 -translate-y-1/2 rounded-full bg-[linear-gradient(90deg,transparent,var(--brand),transparent)]"
              animate={{ left: ['-10%', '100%'] }}
              transition={{ duration: 3.2, repeat: Infinity, ease: 'easeInOut' }}
            />
          )}
        </div>
        <ol className="relative grid gap-3 md:grid-cols-4 md:gap-4">
          {CHAIN.map(({ key, Icon }, index) => (
            <BlurFade key={key} inView delay={0.08 * index}>
              <li className="flex items-start gap-4 rounded-[1.3rem] border border-line/70 bg-white/80 p-4 shadow-card backdrop-blur md:flex-col md:items-center md:p-5 md:text-center">
                <span className="relative grid size-14 shrink-0 place-items-center rounded-2xl bg-ink text-white shadow-lift">
                  <Icon className="size-6" strokeWidth={1.8} aria-hidden="true" />
                  <span className="figure absolute -top-1.5 -right-1.5 grid size-6 place-items-center rounded-full bg-brand text-[0.72rem] font-bold text-on-brand ring-2 ring-white">
                    {index + 1}
                  </span>
                </span>
                <span className="min-w-0">
                  <span className="block text-[1.02rem] font-semibold text-ink">{t(`home.land.chain.${key}`)}</span>
                  <span className="mt-0.5 block text-[0.86rem] leading-snug text-quiet">{t(`home.land.chain.${key}.hint`)}</span>
                </span>
              </li>
            </BlurFade>
          ))}
        </ol>
      </div>
    </section>
  )
}

/** The four things Mizon does; each opens the way in at the right step. */
function Tracks({ onPick }: { onPick: (track: Track) => void }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="tracks-title">
      <Kicker>{t('home.land.tracks.kicker')}</Kicker>
      <h2 id="tracks-title" className="mt-2 text-[clamp(1.4rem,3vw,2rem)] leading-tight font-semibold tracking-[-0.025em] text-ink">
        {t('home.land.tracks.title')}
      </h2>
      <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {TRACKS.map(({ key, Icon, from, to }, index) => (
          <BlurFade key={key} inView delay={0.06 * index}>
            <button
              type="button"
              onClick={() => onPick(key)}
              className="group relative flex h-full w-full items-center gap-4 overflow-hidden rounded-[1.4rem] border border-line/70 bg-white p-4 text-left sm:flex-col sm:items-start sm:gap-0 sm:p-5 shadow-card transition-all hover:-translate-y-1 hover:shadow-lift"
            >
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -top-14 -right-14 size-36 rounded-full opacity-[0.13] blur-2xl transition-opacity group-hover:opacity-25"
                style={{ background: to }}
              />
              <ArrowUpRight className="absolute top-5 right-5 size-5 text-quiet transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-ink" aria-hidden="true" />
              <span
                className="grid size-12 shrink-0 place-items-center rounded-[30%] text-white shadow-[0_10px_20px_-10px_rgb(13_27_42/0.5)]"
                style={{ background: `linear-gradient(140deg, ${from}, ${to})` }}
                aria-hidden="true"
              >
                <Icon className="size-5.5" />
              </span>
              <span className="min-w-0 pr-6 sm:mt-6 sm:pr-0">
                <span className="block text-[1.08rem] font-semibold text-ink">{t(`home.land.track.${key}`)}</span>
                <span className="mt-1 block text-[0.88rem] leading-snug text-quiet">{t(`home.land.track.${key}.hint`)}</span>
              </span>
            </button>
          </BlurFade>
        ))}
      </div>
    </section>
  )
}

function Trust() {
  const { t } = useTranslation()
  return (
    <section aria-label={t('home.land.trust')} className="relative overflow-hidden rounded-[1.8rem] bg-ink px-5 py-6 text-white sm:px-8 sm:py-8">
      <span aria-hidden="true" className="pointer-events-none absolute -top-24 -left-16 size-72 rounded-full bg-[radial-gradient(circle,var(--brand),transparent_65%)] opacity-35" />
      <span aria-hidden="true" className="pointer-events-none absolute -right-20 -bottom-28 size-80 rounded-full bg-[radial-gradient(circle,#7c5cff,transparent_65%)] opacity-30" />
      <p className="relative max-w-[30rem] text-[clamp(1.25rem,2.6vw,1.7rem)] leading-snug font-semibold tracking-[-0.02em]">{t('home.land.trust.title')}</p>
      <ul className="relative mt-5 flex flex-wrap gap-2">
        {TRUST.map(({ key, Icon }) => (
          <li key={key} className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3.5 py-2 text-[0.86rem] text-white/90 ring-1 ring-white/10 backdrop-blur">
            <Icon className={cn('size-4 shrink-0 text-brand')} aria-hidden="true" />
            {t(`home.land.trust.${key}`)}
          </li>
        ))}
      </ul>
    </section>
  )
}

export function Landing({ onPick }: { onPick: (track: Track) => void }) {
  return (
    <div className="mx-auto w-full max-w-[64rem] space-y-16 px-4 pt-4 pb-14 sm:px-8 sm:pt-10">
      <Chain />
      <Tracks onPick={onPick} />
      <Trust />
    </div>
  )
}
