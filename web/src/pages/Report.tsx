// The report after the research, one view at a time beside the sidebar: the overview (a bento of
// the answers), then Location & market, Money, Taxes, Loan, the Business plan, a conversation with
// Centrix and the sources. The address follows: /b/:id, /market, /money, /taxes, /loan, /plan,
// /ask, /sources. The "Ask Centrix" bar at the foot of every view takes a question to /ask.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useEffect, useRef, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'
import { ChatPanel } from '@/components/app/chat'
import { DeleteData } from '@/components/app/shell'
import { AskBar } from '@/components/report/ask'
import { useGoTo, type ViewId } from '@/components/report/kit'
import { LoanSection } from '@/components/report/loan'
import { LocationSection } from '@/components/report/location'
import { MoneySection, useTip } from '@/components/report/money'
import { PlanSection } from '@/components/report/plan'
import { useCurrentView, viewTitleKey } from '@/components/report/sidebar'
import { SourcesView } from '@/components/report/sources'
import { Bento, ReportHead } from '@/components/report/summary'
import { TaxesSection } from '@/components/report/taxes'
import { useQuery } from '@tanstack/react-query'
import { api, pick } from '@/lib/api'
import { useView } from '@/lib/business'
import { tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'

const SECTION_VIEWS = {
  location: LocationSection,
  money: MoneySection,
  taxes: TaxesSection,
  loan: LoanSection,
  plan: PlanSection,
} as const
const NUMBERS: Record<keyof typeof SECTION_VIEWS, number> = { location: 1, money: 2, taxes: 3, loan: 4, plan: 5 }

export default function Report() {
  const { t } = useTranslation()
  const lang = useLang()
  const view = useView()
  const current = useCurrentView()
  const go = useGoTo()
  const navigate = useNavigate()
  const location = useLocation()
  const still = useReducedMotion()
  const types = useQuery({ queryKey: ['business-types'], queryFn: api.businessTypes, staleTime: Infinity })
  // The kind's name from the business itself (ours, or the one the owner named).
  const typeName = tidy(
    pick(view.business.type_names ?? types.data?.types.find((item) => item.key === view.business.business_type)?.names, lang),
  )
  const place = tidy(pick(view.business.place, lang))
  const tip = useTip(view, view.inputs.assumptions.customers_per_day.expected)

  // A question from the Ask Centrix bar arrives with the move to /ask, and is sent once.
  const question = (location.state as { question?: string | null } | null)?.question ?? null

  // Each view starts at its top.
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    window.scrollTo({ top: 0 })
  }, [current])

  useEffect(() => {
    const name = t(viewTitleKey(current))
    document.title = typeName ? `${name} · ${typeName} · Centrix` : `${name} · Centrix`
  }, [current, typeName, t])

  let body: ReactNode
  if (current === 'summary') {
    body = (
      <>
        <ReportHead view={view} typeName={typeName} place={place} tip={tip} />
        <Bento view={view} />
      </>
    )
  } else if (current === 'ask') {
    body = (
      <ChatPanel
        businessId={view.business.id}
        initial={question}
        onInitialUsed={() => navigate(location.pathname, { replace: true, state: null })}
        className="h-[calc(100dvh-3.5rem-3rem)] sm:h-[calc(100dvh-3.5rem-4rem)] lg:h-[calc(100dvh-5rem)]"
      />
    )
  } else if (current === 'sources') {
    body = <SourcesView view={view} />
  } else {
    const Section = SECTION_VIEWS[current]
    body = <Section view={view} number={NUMBERS[current]} />
  }

  return (
    <>
      <AnimatePresence mode="wait" initial={false}>
        <motion.section
          key={current}
          id={current}
          aria-label={t(viewTitleKey(current))}
          initial={still ? { opacity: 0 } : { opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: still ? 0 : 0.2, ease: [0.22, 1, 0.36, 1] }}
          className={current === 'ask' ? '-mb-30 sm:-mb-28 lg:-mb-26' : undefined}
        >
          {body}
          {current !== 'ask' && <Footer id={view.business.id} />}
        </motion.section>
      </AnimatePresence>

      {current !== 'ask' && <AskBar businessId={view.business.id} onAsk={(text) => go('ask' satisfies ViewId, { question: text })} />}
    </>
  )
}

function Footer({ id }: { id: string }) {
  const { t } = useTranslation()
  return (
    <footer className="mt-20 flex flex-col gap-3 border-t border-line pt-5 text-[0.82rem] text-quiet sm:flex-row sm:items-center sm:justify-between">
      <p>{t('report.disclaimer')}</p>
      <DeleteData id={id} className="self-start text-quiet decoration-line hover:text-ink sm:self-auto" />
    </footer>
  )
}
