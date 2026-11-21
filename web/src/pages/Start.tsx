import { MotionConfig } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { Logo } from '@/components/brand/logo'
import { Bento } from '@/components/start/bento'
import { AgentCanvas } from '@/components/start/canvas'
import { Footer } from '@/components/start/footer'
import { LanguageSwitch } from '@/components/start/language'
import { Hero } from '@/components/start/prompt'

function SectionHead({ kicker, title, lead }: { kicker: string; title: string; lead?: string }) {
  return (
    <div className="max-w-[44rem]">
      <p className="text-[0.8rem] font-semibold tracking-[0.08em] text-violet-ink uppercase">{kicker}</p>
      <h2 className="mt-2 text-[clamp(1.7rem,3.4vw,2.6rem)] leading-[1.06] font-semibold text-ink">{title}</h2>
      {lead && <p className="mt-3 text-[1.02rem] leading-relaxed text-quiet">{lead}</p>}
    </div>
  )
}

/** The landing page. The old sign-up address `/?new` now opens the intake. */
export default function Start() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  if (params.has('new')) return <Navigate to="/start" replace />

  return (
    <MotionConfig reducedMotion="user">
      <div className="dotgrid min-h-dvh overflow-x-clip bg-frost">
        <a href="#main" className="skip-link">
          {t('common.skip')}
        </a>
        <header className="sticky top-0 z-40 border-b border-transparent bg-frost/70 backdrop-blur-md">
          <div className="mx-auto flex max-w-[76rem] items-center justify-between gap-4 px-4 py-3.5 sm:px-8">
            <Link to="/" aria-label="Centrix" className="rounded-full">
              <Logo />
            </Link>
            <LanguageSwitch size="sm" />
          </div>
        </header>
        <main id="main">
          <Hero />
          <section className="mx-auto max-w-[76rem] px-4 pb-20 sm:px-8">
            <SectionHead kicker={t('start.canvas.kicker')} title={t('start.canvas.title')} lead={t('start.canvas.lead')} />
            <div className="mt-8">
              <AgentCanvas />
            </div>
          </section>
          <section className="mx-auto max-w-[76rem] px-4 pb-20 sm:px-8">
            <SectionHead kicker={t('start.bento.kicker')} title={t('start.bento.title')} />
            <div className="mt-8">
              <Bento />
            </div>
          </section>
        </main>
        <Footer />
      </div>
    </MotionConfig>
  )
}
