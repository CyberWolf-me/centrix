import { ArrowRight } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Centrix, CentrixSays } from '@/components/brand/centrix'
import { Logo } from '@/components/brand/logo'
import { LanguageSwitch } from './language'

/** A last call with Centrix dozing on it (hover wakes it), then one line of fine print. */
export function Footer() {
  const { t } = useTranslation()
  const [awake, setAwake] = useState(false)

  return (
    <footer className="mx-auto max-w-[76rem] px-4 pb-10 sm:px-8">
      <div
        className="dotgrid-dark relative overflow-hidden rounded-[1.75rem] bg-ink px-6 py-10 sm:px-10 sm:py-12"
        onPointerEnter={() => setAwake(true)}
        onPointerLeave={() => setAwake(false)}
      >
        <div className="pointer-events-none absolute -right-24 -bottom-32 size-96 rounded-full bg-[radial-gradient(circle,rgb(79_143_255/0.4),transparent_65%)]" />
        <div className="relative grid items-center gap-8 md:grid-cols-[minmax(0,1fr)_auto]">
          <div>
            <h2 className="max-w-[20ch] text-[clamp(1.8rem,3.6vw,2.8rem)] leading-[1.05] font-semibold text-white">
              {t('start.footer.title')}
            </h2>
            <Link
              to="/start"
              onFocus={() => setAwake(true)}
              onBlur={() => setAwake(false)}
              className="group mt-7 inline-flex h-12 items-center gap-2 rounded-full bg-brand pr-2 pl-5 font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover"
            >
              {t('start.go')}
              <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:translate-x-0.5">
                <ArrowRight className="size-4" aria-hidden="true" />
              </span>
            </Link>
          </div>
          <div className="relative hidden justify-self-end md:block" aria-hidden="true">
            <AnimatePresence>
              {awake && (
                <motion.div
                  className="absolute right-[85%] bottom-[60%] w-max max-w-[13rem]"
                  initial={{ opacity: 0, y: 8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 6, scale: 0.95 }}
                  transition={{ duration: 0.2 }}
                >
                  <CentrixSays tail="right" className="text-[0.92rem]">
                    {t('start.footer.awake')}
                  </CentrixSays>
                </motion.div>
              )}
            </AnimatePresence>
            <Centrix mood={awake ? 'happy' : 'sleep'} size={170} look={awake ? 'left' : 'center'} />
          </div>
        </div>
      </div>
      <div className="mt-6 flex flex-col gap-4 px-1 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Logo />
          <p className="text-[0.85rem] text-quiet">{t('start.footer.made')}</p>
        </div>
        <LanguageSwitch size="sm" />
      </div>
      <p className="mt-4 px-1 text-[0.8rem] text-quiet">{t('start.footer.line')}</p>
    </footer>
  )
}
