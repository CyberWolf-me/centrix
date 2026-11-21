// The report's sidebar, after the calm app sidebars of studio tools: the logo, a box to switch
// between the businesses made in this browser, the sections as a list with thin icons, the tools
// (Ask Centrix, the research, the PDF), and pinned at the foot the sources, the language and
// Centrix's voice. On a phone the same list slides out from a slim top bar.

import { useQueries, useQuery } from '@tanstack/react-query'
import {
  Check,
  ChevronsUpDown,
  CircleAlert,
  CirclePlay,
  Download,
  LoaderCircle,
  Menu,
  MessageSquareText,
  Plus,
  ShieldCheck,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react'
import { LayoutGroup, motion, useReducedMotion } from 'motion/react'
import { useEffect, useId, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Wordmark } from '@/components/app/brand'
import { Centrix } from '@/components/brand/centrix'
import { Mark } from '@/components/brand/logo'
import { LanguageSwitch } from '@/components/start/language'
import { TypeIcon } from '@/components/start/type-icon'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Sheet, SheetClose, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { api, ApiError, pick, type Business, type BusinessView } from '@/lib/api'
import { tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { forgetBusiness, useRecentBusinesses } from '@/lib/recent'
import { cn } from '@/lib/utils'
import { useVoice } from '@/lib/voice'
import { SECTIONS, viewOf, viewPath, type ViewId } from './kit'
import { downloadPdf } from './plan'

/** The view on screen, read from the address. */
export function useCurrentView(): ViewId {
  return viewOf(useParams().section)
}

/** The name a view goes by in the sidebar and the phone's top bar. */
export function viewTitleKey(view: ViewId): string {
  if (view === 'summary') return 'report.nav.overview'
  return `report.nav.${view}`
}

function useTypeName(business: Business | undefined): string {
  const lang = useLang()
  const types = useQuery({ queryKey: ['business-types'], queryFn: api.businessTypes, staleTime: Infinity })
  if (!business) return ''
  // The kind's name from the business itself (ours, or the one the owner named).
  return tidy(pick(business.type_names ?? types.data?.types.find((item) => item.key === business.business_type)?.names, lang))
}

/* ------------------------------------------------------------------ the business switcher */

function BusinessRow({ business, current }: { business: Business; current: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const name = useTypeName(business)
  const place = tidy(pick(business.place, lang))
  return (
    <Link
      to={viewPath(business.id, 'summary')}
      aria-current={current ? 'page' : undefined}
      className={cn(
        'flex items-center gap-3 rounded-[10px] px-2 py-2 text-left transition-colors',
        current ? 'bg-frost' : 'hover:bg-frost',
      )}
    >
      <span className="grid size-8 shrink-0 place-items-center rounded-[9px] bg-ink text-brand" aria-hidden="true">
        <TypeIcon type={business.business_type} className="size-4" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[0.88rem] font-medium text-ink">{name || '…'}</span>
        <span className="block truncate text-[0.76rem] text-quiet">{place}</span>
      </span>
      {current && (
        <span className="flex items-center gap-1 text-[0.72rem] font-medium text-brand-ink">
          <Check className="size-3.5" strokeWidth={2} aria-hidden="true" />
          <span className="sr-only">{t('report.switch.current')}</span>
        </span>
      )}
    </Link>
  )
}

function BusinessSwitch({ view }: { view: BusinessView | undefined }) {
  const { t } = useTranslation()
  const lang = useLang()
  const { id } = useParams()
  const name = useTypeName(view?.business)
  const place = view ? tidy(pick(view.business.place, lang)) : ''
  const [open, setOpen] = useState(false)
  const recent = useRecentBusinesses()
  const ids = [...new Set([id as string, ...recent])]
  // Names come from the server; a business that is gone leaves the list.
  const others = useQueries({
    queries: ids.map((other) => ({
      queryKey: ['business', other],
      queryFn: () => api.business(other),
      enabled: open,
      staleTime: 60_000,
      retry: false,
    })),
  })
  useEffect(() => {
    others.forEach((query, index) => {
      if (query.error instanceof ApiError && query.error.status === 404) forgetBusiness(ids[index])
    })
  })

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        aria-label={t('report.switch.label')}
        className="group flex w-full items-center gap-3 rounded-[14px] border border-line bg-white p-2 pr-3 text-left shadow-[0_1px_2px_rgb(13_27_42/0.04)] transition-colors hover:border-ink/15 hover:bg-cloud data-[popup-open]:border-ink/15 data-[popup-open]:bg-cloud"
      >
        <span className="grid size-10 shrink-0 place-items-center overflow-hidden rounded-[11px] bg-brand-wash" aria-hidden="true">
          <Centrix mood="idle" size={34} look="right" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[0.9rem] font-semibold leading-tight text-ink">{name || '…'}</span>
          <span className="mt-0.5 block truncate text-[0.78rem] leading-tight text-quiet">{place}</span>
        </span>
        <ChevronsUpDown className="size-4 shrink-0 text-quiet group-hover:text-ink" strokeWidth={1.75} aria-hidden="true" />
      </PopoverTrigger>
      <PopoverContent
        align="start"
        sideOffset={6}
        className="w-[var(--anchor-width)] min-w-[15rem] gap-1 rounded-[16px] border border-line bg-white p-1.5 shadow-window ring-0"
      >
        <p className="px-2 pb-1 pt-1.5 text-[0.72rem] font-medium text-quiet">{t('report.switch.title')}</p>
        <div className="max-h-[50vh] space-y-0.5 overflow-y-auto">
          {ids.map((other, index) => {
            const data = other === id ? view : others[index]?.data
            if (!data) return null
            return <BusinessRow key={other} business={data.business} current={other === id} />
          })}
        </div>
        <div className="mt-1 border-t border-line pt-1">
          <Link
            to="/start"
            className="flex items-center gap-3 rounded-[10px] px-2 py-2 text-[0.88rem] font-medium text-ink transition-colors hover:bg-frost"
          >
            <span className="grid size-8 place-items-center rounded-[9px] border border-dashed border-ink/25 text-ink" aria-hidden="true">
              <Plus className="size-4" strokeWidth={1.75} />
            </span>
            {t('app.new')}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  )
}

/* ------------------------------------------------------------------ items */

const itemClass =
  'relative flex h-10 w-full items-center gap-3 rounded-[10px] px-3 text-left text-[0.9rem] font-medium outline-offset-[-2px] transition-colors'

function Pill() {
  const still = useReducedMotion()
  return (
    <motion.span
      layoutId="nav-pill"
      transition={still ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 36 }}
      className="absolute inset-0 rounded-[10px] bg-brand-wash shadow-[inset_0_0_0_1px_rgb(20_99_255/0.16)]"
      aria-hidden="true"
    />
  )
}

function NavItem({
  to,
  icon,
  label,
  active = false,
  trailing,
  onNavigate,
}: {
  to: string
  icon: ReactNode
  label: string
  active?: boolean
  trailing?: ReactNode
  onNavigate?: () => void
}) {
  return (
    <Link
      to={to}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
      className={cn(itemClass, active ? 'text-ink' : 'text-ink/70 hover:bg-frost hover:text-ink')}
    >
      {active && <Pill />}
      <span className={cn('relative grid size-5 place-items-center [&_svg]:size-[1.15rem]', active ? 'text-brand-ink' : 'text-quiet')} aria-hidden="true">
        {icon}
      </span>
      <span className="relative min-w-0 flex-1 truncate">{label}</span>
      {trailing && <span className="relative">{trailing}</span>}
    </Link>
  )
}

function PdfItem({ id }: { id: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'failed'>('idle')
  useEffect(() => {
    if (state !== 'done' && state !== 'failed') return
    const timer = setTimeout(() => setState('idle'), 2600)
    return () => clearTimeout(timer)
  }, [state])
  const icon =
    state === 'busy' ? (
      <LoaderCircle className="animate-spin" strokeWidth={1.75} />
    ) : state === 'done' ? (
      <Check className="text-profit" strokeWidth={2} />
    ) : state === 'failed' ? (
      <CircleAlert className="text-loss" strokeWidth={1.75} />
    ) : (
      <Download strokeWidth={1.75} />
    )
  const label =
    state === 'busy' ? t('report.nav.pdfBusy') : state === 'done' ? t('report.pdf.done') : state === 'failed' ? t('report.pdf.failed') : t('report.nav.pdf')
  return (
    <button
      type="button"
      disabled={state === 'busy'}
      onClick={() => {
        setState('busy')
        downloadPdf(id, lang).then(
          () => setState('done'),
          () => setState('failed'),
        )
      }}
      className={cn(itemClass, 'text-ink/70 hover:bg-frost hover:text-ink disabled:cursor-progress')}
    >
      <span className="grid size-5 place-items-center text-quiet [&_svg]:size-[1.15rem]" aria-hidden="true">
        {icon}
      </span>
      <span className="min-w-0 flex-1 truncate" aria-live="polite">
        {label}
      </span>
      <span className="rounded-md border border-line px-1.5 py-px text-[0.66rem] font-semibold tracking-wide text-quiet">PDF</span>
    </button>
  )
}

function VoiceToggle() {
  const { t } = useTranslation()
  const voice = useVoice()
  if (!voice.available) return null
  return (
    <button
      type="button"
      onClick={voice.toggle}
      aria-pressed={voice.on}
      aria-label={t('run.voice')}
      title={t(voice.on ? 'run.voice.mute' : 'run.voice.unmute')}
      className={cn(
        'grid size-9 shrink-0 place-items-center rounded-full border border-line bg-white transition-colors hover:text-ink',
        voice.on ? 'text-ink' : 'text-quiet',
      )}
    >
      {voice.on ? (
        <Volume2 className={cn('size-4', voice.speaking && 'text-violet')} strokeWidth={1.75} aria-hidden="true" />
      ) : (
        <VolumeX className="size-4" strokeWidth={1.75} aria-hidden="true" />
      )}
    </button>
  )
}

function GroupLabel({ children }: { children: ReactNode }) {
  return <p className="px-3 pb-1.5 text-[0.74rem] font-medium text-quiet">{children}</p>
}

/* ------------------------------------------------------------------ the sidebar */

/** Everything in the sidebar; the desktop column and the phone drawer both show this. */
export function SidebarBody({ view, onNavigate }: { view: BusinessView | undefined; onNavigate?: () => void }) {
  const { t } = useTranslation()
  const { id } = useParams()
  const business = id as string
  const current = useCurrentView()
  const group = useId()

  return (
    <LayoutGroup id={group}>
      <div className="flex h-full min-h-0 flex-col">
        <div className="px-5 pb-5 pt-5">
          <Wordmark />
        </div>
        <div className="px-3">
          <BusinessSwitch view={view} />
        </div>

        <nav aria-label={t('report.nav.main')} className="mt-6 min-h-0 flex-1 overflow-y-auto px-3 pb-4">
          <GroupLabel>{t('report.nav.group')}</GroupLabel>
          <ul className="space-y-0.5">
            {SECTIONS.map(({ id: section, icon: Icon }) => (
              <li key={section}>
                <NavItem
                  to={viewPath(business, section)}
                  icon={<Icon strokeWidth={1.75} />}
                  label={t(viewTitleKey(section))}
                  active={current === section}
                  onNavigate={onNavigate}
                />
              </li>
            ))}
          </ul>

          <div className="mt-6">
            <GroupLabel>{t('report.nav.tools')}</GroupLabel>
            <ul className="space-y-0.5">
              <li>
                <NavItem
                  to={viewPath(business, 'ask')}
                  icon={<MessageSquareText strokeWidth={1.75} />}
                  label={t('report.nav.ask')}
                  active={current === 'ask'}
                  onNavigate={onNavigate}
                  trailing={<span className="block size-1.5 rounded-full bg-violet" aria-hidden="true" />}
                />
              </li>
              <li>
                <NavItem to={`/b/${business}/run`} icon={<CirclePlay strokeWidth={1.75} />} label={t('report.nav.run')} onNavigate={onNavigate} />
              </li>
              <li>
                <PdfItem id={business} />
              </li>
            </ul>
          </div>
        </nav>

        <div className="space-y-3 border-t border-line px-3 pb-4 pt-3">
          <NavItem
            to={viewPath(business, 'sources')}
            icon={<ShieldCheck strokeWidth={1.75} />}
            label={t('report.nav.sources')}
            active={current === 'sources'}
            onNavigate={onNavigate}
          />
          <div className="flex items-center gap-2 px-1">
            <LanguageSwitch size="sm" className="flex-1 justify-between shadow-none [&>button]:flex-1" />
            <VoiceToggle />
          </div>
        </div>
      </div>
    </LayoutGroup>
  )
}

/** The desktop sidebar: a white column, sticky, the full height of the window. */
export function Sidebar({ view }: { view: BusinessView | undefined }) {
  return (
    <aside className="sticky top-0 hidden h-dvh w-66 shrink-0 self-start border-r border-line bg-white lg:block">
      <SidebarBody view={view} />
    </aside>
  )
}

/** The phone's slim top bar: the menu, the mark and the view on screen; the drawer it opens. */
export function MobileBar({ view }: { view: BusinessView | undefined }) {
  const { t } = useTranslation()
  const current = useCurrentView()
  const { id } = useParams()
  const location = useLocation()
  // The drawer belongs to the page it was opened on: any move elsewhere closes it.
  const [openOn, setOpenOn] = useState<string | null>(null)
  const open = openOn === location.key
  const setOpen = (next: boolean) => setOpenOn(next ? location.key : null)

  return (
    <>
      <header className="sticky top-0 z-40 flex h-14 items-center gap-2 border-b border-line bg-white/90 px-2 backdrop-blur-md lg:hidden">
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label={t('report.nav.menu')}
          aria-expanded={open}
          className="grid size-10 place-items-center rounded-full text-ink transition-colors hover:bg-frost"
        >
          <Menu className="size-5" strokeWidth={1.75} aria-hidden="true" />
        </button>
        <Link to="/" aria-label="Centrix" className="shrink-0">
          <Mark className="size-7" />
        </Link>
        <span aria-hidden="true" className="mx-1 h-5 w-px bg-line" />
        <p className="min-w-0 flex-1 truncate text-[0.95rem] font-semibold text-ink">{t(viewTitleKey(current))}</p>
        <Link
          to={viewPath(id as string, 'ask')}
          aria-label={t('report.nav.ask')}
          className={cn(
            'grid size-10 shrink-0 place-items-center rounded-full transition-colors',
            current === 'ask' ? 'bg-brand-wash' : 'hover:bg-frost',
          )}
        >
          <Centrix mood="listen" size={30} />
        </Link>
      </header>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" showCloseButton={false} className="w-[18rem] max-w-[86vw] gap-0 border-r border-line bg-white p-0 data-[side=left]:w-[18rem]">
          <SheetTitle className="sr-only">{t('report.nav.main')}</SheetTitle>
          <SheetClose
            aria-label={t('report.nav.close')}
            className="absolute right-3 top-4 z-10 grid size-9 place-items-center rounded-full text-quiet transition-colors hover:bg-frost hover:text-ink"
          >
            <X className="size-4.5" strokeWidth={1.75} aria-hidden="true" />
          </SheetClose>
          <SidebarBody view={view} onNavigate={() => setOpen(false)} />
        </SheetContent>
      </Sheet>
    </>
  )
}
