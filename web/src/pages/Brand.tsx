import { useTranslation } from 'react-i18next'
import { Mizon, MizonSays, type MizonMood } from '@/components/brand/mizon'
import { AgentCursor } from '@/components/brand/cursor'
import { Logo, Mark } from '@/components/brand/logo'
import { LanguageSwitch } from '@/components/start/language'

// The brand sheet: Mizon in every mood, the cursors, the mark, the palette and the type.
const MOODS: MizonMood[] = ['idle', 'listen', 'search', 'read', 'think', 'count', 'write', 'happy', 'celebrate', 'sleep']

const SWATCHES: [string, string, string][] = [
  ['brand', '#c2f03a', 'brand.swatch.brand'],
  ['violet', '#7c5cff', 'brand.swatch.violet'],
  ['sky', '#2e90fa', 'brand.swatch.sky'],
  ['ink', '#0d1b2a', 'brand.swatch.ink'],
  ['frost', '#eef1f5', 'brand.swatch.frost'],
  ['profit', '#12a150', 'brand.swatch.profit'],
  ['loss', '#e5484d', 'brand.swatch.loss'],
  ['gold', '#e2b203', 'brand.swatch.gold'],
]

// Three brand colours to choose from, each applied to one panel through the brand variables.
const OPTIONS: { id: string; on: string; vars: Record<string, string> }[] = [
  { id: 'lime', on: '#0d1b2a', vars: { '--brand': '#c2f03a', '--brand-hover': '#b3e325', '--brand-ink': '#4a6400', '--brand-strong': '#5f8200', '--brand-wash': '#f5fbdd', '--brand-deep': '#2c3d00' } },
  { id: 'emerald', on: '#0d1b2a', vars: { '--brand': '#2bd9a3', '--brand-hover': '#1fc892', '--brand-ink': '#0a6a4d', '--brand-strong': '#0b7f5c', '--brand-wash': '#e3faf2', '--brand-deep': '#053d2c' } },
  { id: 'cobalt', on: '#ffffff', vars: { '--brand': '#3d6bff', '--brand-hover': '#2f5cf0', '--brand-ink': '#2347d6', '--brand-strong': '#2f5cf0', '--brand-wash': '#e9eeff', '--brand-deep': '#142a80' } },
]

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-14">
      <h2 className="text-[0.8rem] font-semibold tracking-[0.08em] text-quiet uppercase font-sans">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  )
}

export default function Brand() {
  const { t } = useTranslation()
  return (
    <div className="dotgrid min-h-dvh bg-frost">
      <header className="mx-auto flex max-w-[76rem] items-center justify-between gap-4 px-4 py-5 sm:px-8">
        <Logo />
        <LanguageSwitch />
      </header>
      <main className="mx-auto max-w-[76rem] px-4 pb-24 sm:px-8">
        <div className="grid items-center gap-8 rounded-[1.75rem] border border-line bg-white p-6 shadow-window sm:p-10 md:grid-cols-[1fr_auto]">
          <div>
            <p className="text-[0.85rem] font-semibold text-brand-ink">{t('brand.kicker')}</p>
            <h1 className="mt-2 text-[clamp(2rem,4.4vw,3.4rem)] leading-[1.02] font-semibold text-ink">{t('brand.title')}</h1>
            <p className="mt-4 max-w-[52ch] text-[1.05rem] text-quiet">{t('brand.lead')}</p>
          </div>
          <div className="flex items-end gap-4 justify-self-center">
            <MizonSays tail="right" className="mb-24 max-w-[14rem]">
              {t('brand.hello')}
            </MizonSays>
            <Mizon mood="idle" look="follow" size={220} label="Mizon" />
          </div>
        </div>

        <Section title={t('brand.options')}>
          <ul className="grid gap-3 md:grid-cols-3">
            {OPTIONS.map((option) => (
              <li
                key={option.id}
                style={option.vars as React.CSSProperties}
                className="flex flex-col items-center gap-3 rounded-[1.25rem] border border-line bg-white px-4 pt-5 pb-4 shadow-card"
              >
                <Mizon mood="happy" size={128} />
                <span className="rounded-full px-5 py-2.5 text-[0.95rem] font-semibold" style={{ background: 'var(--brand)', color: option.on }}>
                  {t('brand.option.cta')}
                </span>
                <span className="num rounded-full bg-brand-wash px-3 py-1 text-[0.85rem] font-semibold text-brand-ink">{t('brand.option.pill')}</span>
                <p className="text-[0.9rem] font-medium text-ink">
                  {t(`brand.option.${option.id}`)} <span className="mono text-quiet">{option.vars['--brand']}</span>
                </p>
              </li>
            ))}
          </ul>
        </Section>

        <Section title={t('brand.moods')}>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {MOODS.map((mood) => (
              <li key={mood} className="flex flex-col items-center rounded-[1.25rem] border border-line bg-white px-3 pt-4 pb-3 shadow-card">
                <Mizon mood={mood} size={132} />
                <p className="mono mt-1 text-[0.8rem] text-quiet">{mood}</p>
                <p className="text-center text-[0.85rem] font-medium text-ink">{t(`brand.mood.${mood}`)}</p>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex flex-wrap items-end gap-5 rounded-[1.25rem] border border-line bg-white p-5 shadow-card">
            {[24, 32, 48, 64, 96].map((size) => (
              <div key={size} className="flex flex-col items-center gap-1">
                <Mizon mood="idle" size={size} />
                <span className="mono text-[0.72rem] text-quiet">{size}</span>
              </div>
            ))}
            <MizonSays tail="left" className="ml-2 max-w-sm">
              {t('brand.says')}
            </MizonSays>
            <MizonSays tail="bottom" tone="dark" className="max-w-xs">
              {t('brand.saysDark')}
            </MizonSays>
          </div>
        </Section>

        <Section title={t('brand.cursors')}>
          <div className="dotgrid relative h-44 overflow-hidden rounded-[1.25rem] border border-line bg-cloud">
            <AgentCursor role="scout" label="Mizon · Scout" x={40} y={30} />
            <AgentCursor role="analyst" label="Mizon · Analyst" x={260} y={80} />
            <AgentCursor role="tax" label="Mizon · Tax" x={120} y={110} />
            <AgentCursor role="writer" label="Mizon · Writer" x={380} y={40} />
          </div>
        </Section>

        <Section title={t('brand.mark')}>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="grid h-36 place-items-center rounded-[1.25rem] border border-line bg-white">
              <Logo className="scale-150" />
            </div>
            <div className="grid h-36 place-items-center rounded-[1.25rem] bg-ink">
              <Logo tone="dark" className="scale-150" />
            </div>
            <div className="flex h-36 items-center justify-center gap-5 rounded-[1.25rem] border border-line bg-white">
              {[16, 24, 32, 48].map((size) => (
                <span key={size} style={{ width: size, height: size }} className="inline-flex [&>svg]:size-full">
                  <Mark />
                </span>
              ))}
            </div>
          </div>
        </Section>

        <Section title={t('brand.palette')}>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {SWATCHES.map(([name, hex, use]) => (
              <li key={name} className="overflow-hidden rounded-[1.1rem] border border-line bg-white">
                <div className="h-16" style={{ background: hex }} />
                <div className="px-3 py-2.5">
                  <p className="flex items-baseline justify-between text-[0.9rem] font-semibold text-ink">
                    {name} <span className="mono text-[0.75rem] font-normal text-quiet">{hex}</span>
                  </p>
                  <p className="text-[0.8rem] text-quiet">{t(use)}</p>
                </div>
              </li>
            ))}
          </ul>
        </Section>

        <Section title={t('brand.type')}>
          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-[1.25rem] border border-line bg-white p-5">
              <p className="mono text-[0.75rem] text-quiet">Geologica</p>
              <p className="figure mt-2 text-[3rem] leading-none font-semibold text-ink">16,4</p>
              <p className="mt-2 font-heading text-[1.4rem] font-semibold text-ink">O‘zbekcha · Русский</p>
            </div>
            <div className="rounded-[1.25rem] border border-line bg-white p-5">
              <p className="mono text-[0.75rem] text-quiet">Golos Text</p>
              <p className="mt-2 text-[1.05rem] text-ink">{t('brand.body')}</p>
              <p className="num mt-2 text-[1.1rem] font-semibold text-ink">1 234 567 so‘m</p>
            </div>
            <div className="rounded-[1.25rem] bg-ink p-5">
              <p className="mono text-[0.75rem] text-white/60">JetBrains Mono</p>
              <p className="mono mt-2 text-[0.9rem] leading-relaxed text-[#dcf78f]">GET stat.uz/en/statistics</p>
              <p className="mono text-[0.9rem] leading-relaxed text-white/80">200 · 0.42 s · 12 rows</p>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button type="button" className="h-12 rounded-full bg-brand px-6 font-semibold text-ink shadow-cta hover:bg-brand-hover">
              {t('start.go')}
            </button>
            <button type="button" className="h-12 rounded-full bg-ink px-6 font-semibold text-white hover:bg-ink-soft">
              {t('start.example')}
            </button>
            <button type="button" className="h-12 rounded-full border border-line bg-white px-6 font-semibold text-ink">
              {t('intake.back')}
            </button>
          </div>
        </Section>
      </main>
    </div>
  )
}
