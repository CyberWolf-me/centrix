// The workspace's sidebar: the logo, whose money this is, the views as a list with thin icons,
// the review to watch again, and at the foot the language and Mizon's voice. On a phone the
// views a thumb needs first are tabs along the bottom edge, and the full list is a drawer.

import {
  ArrowLeftRight,
  BookOpenText,
  CirclePlay,
  HandCoins,
  LayoutDashboard,
  LineChart,
  Menu,
  Mic,
  PiggyBank,
  Plus,
  ReceiptText,
  ShieldCheck,
  Volume2,
  VolumeX,
  X,
  type LucideIcon,
} from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { Wordmark } from '@/components/app/brand'
import { Mark } from '@/components/brand/logo'
import { Mizon } from '@/components/brand/mizon'
import { LanguageSwitch } from '@/components/start/language'
import { Sheet, SheetClose, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { cn } from '@/lib/utils'
import { useVoice } from '@/lib/voice'
import { profileName, viewsOf, waiting, type WorkspaceData, type WorkspaceView } from '@/lib/workspace'

export const VIEW_ICONS: Record<WorkspaceView, LucideIcon> = {
  overview: LayoutDashboard,
  spending: ArrowLeftRight,
  savings: PiggyBank,
  loans: HandCoins,
  taxes: ReceiptText,
  ledger: BookOpenText,
  cashflow: LineChart,
  actions: ShieldCheck,
}

export function viewPath(id: string, view: WorkspaceView): string {
  return view === 'overview' ? `/w/${id}` : `/w/${id}/${view}`
}

const itemClass =
  'group relative flex min-h-10 w-full items-center gap-3 rounded-[10px] px-3 py-2 text-left text-[0.92rem] font-medium transition-colors'

function NavItem({
  to,
  icon,
  label,
  active,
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
      className={cn(itemClass, active ? 'bg-frost text-ink' : 'text-ink/70 hover:bg-frost hover:text-ink')}
    >
      {active && <span aria-hidden="true" className="absolute top-2 bottom-2 left-0 w-[3px] rounded-full bg-brand-strong" />}
      <span className={cn('grid size-5 place-items-center [&_svg]:size-[1.15rem]', active ? 'text-ink' : 'text-quiet')} aria-hidden="true">
        {icon}
      </span>
      <span className="min-w-0 flex-1 truncate">{label}</span>
      {trailing}
    </Link>
  )
}

function GroupLabel({ children }: { children: ReactNode }) {
  return <p className="px-3 pb-1.5 text-[0.74rem] font-medium text-quiet">{children}</p>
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

function Owner({ workspace }: { workspace: WorkspaceData | undefined }) {
  const { t } = useTranslation()
  const name = workspace ? profileName(workspace) : ''
  return (
    <div className="flex items-center gap-3 rounded-[14px] border border-line bg-white p-2 pr-3 shadow-[0_1px_2px_rgb(13_27_42/0.04)]">
      <span className="grid size-10 shrink-0 place-items-center overflow-hidden rounded-[11px] bg-brand-wash" aria-hidden="true">
        <Mizon mood="idle" size={34} look="right" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[0.9rem] leading-tight font-semibold text-ink">{name || '…'}</span>
        <span className="mt-0.5 block truncate text-[0.78rem] leading-tight text-quiet">
          {workspace ? t(`ws.kind.${workspace.kind === 'business' ? 'business' : 'personal'}`) : ''}
        </span>
      </span>
    </div>
  )
}

/** Everything in the sidebar; the desktop column and the phone drawer both show this. */
function NavBody({
  id,
  workspace,
  current,
  onNavigate,
}: {
  id: string
  workspace: WorkspaceData | undefined
  current: WorkspaceView
  onNavigate?: () => void
}) {
  const { t } = useTranslation()
  const open = workspace ? waiting(workspace.proposals).length : 0
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="px-5 pt-5 pb-5">
        <Wordmark />
      </div>
      <div className="px-3">
        <Owner workspace={workspace} />
      </div>

      <nav aria-label={t('ws.nav.main')} className="mt-6 min-h-0 flex-1 overflow-y-auto px-3 pb-4">
        <GroupLabel>{t('ws.nav.group')}</GroupLabel>
        <ul className="space-y-0.5">
          {viewsOf(workspace).map((view) => {
            const Icon = VIEW_ICONS[view]
            return (
              <li key={view}>
                <NavItem
                  to={viewPath(id, view)}
                  icon={<Icon strokeWidth={1.75} />}
                  label={t(`ws.view.${view}`)}
                  active={current === view}
                  onNavigate={onNavigate}
                  trailing={
                    view === 'actions' && open > 0 ? (
                      <span className="figure grid min-w-5 place-items-center rounded-full bg-brand px-1.5 text-[0.72rem] font-semibold text-on-brand">{open}</span>
                    ) : undefined
                  }
                />
              </li>
            )
          })}
        </ul>

        <div className="mt-6">
          <GroupLabel>{t('ws.nav.tools')}</GroupLabel>
          <ul className="space-y-0.5">
            <li>
              <NavItem to={`/w/${id}/run`} icon={<CirclePlay strokeWidth={1.75} />} label={t('ws.nav.run')} onNavigate={onNavigate} />
            </li>
            <li>
              <NavItem to="/" icon={<Plus strokeWidth={1.75} />} label={t('ws.nav.new')} onNavigate={onNavigate} />
            </li>
          </ul>
        </div>
      </nav>

      <div className="border-t border-line px-3 pt-3 pb-4">
        <div className="flex items-center gap-2 px-1">
          <LanguageSwitch size="sm" className="flex-1 justify-between shadow-none [&>button]:flex-1" />
          <VoiceToggle />
        </div>
      </div>
    </div>
  )
}

/** The desktop sidebar: a white column, sticky, the full height of the window. */
export function WorkspaceSidebar(props: { id: string; workspace: WorkspaceData | undefined; current: WorkspaceView }) {
  return (
    <aside className="sticky top-0 hidden h-dvh w-66 shrink-0 self-start border-r border-line bg-white lg:block">
      <NavBody {...props} />
    </aside>
  )
}

/** The four views a thumb reaches first on a phone; the rest sit behind "More". */
const PHONE_TABS: Record<'personal' | 'business', readonly WorkspaceView[]> = {
  personal: ['overview', 'spending', 'savings', 'actions'],
  business: ['overview', 'cashflow', 'taxes', 'actions'],
}

/** The phone: a slim top bar naming the view, and the views as tabs along the bottom edge
 * (the rest, the tools and the language behind "More", in a drawer). */
export function WorkspaceMobileBar(props: { id: string; workspace: WorkspaceData | undefined; current: WorkspaceView }) {
  const { t } = useTranslation()
  const location = useLocation()
  // The drawer belongs to the page it was opened on: any move elsewhere closes it.
  const [openOn, setOpenOn] = useState<string | null>(null)
  const open = openOn === location.key
  const setOpen = (next: boolean) => setOpenOn(next ? location.key : null)
  const tabs = PHONE_TABS[props.workspace?.kind === 'business' ? 'business' : 'personal']
  const waitingNow = props.workspace ? waiting(props.workspace.proposals).length : 0
  const elsewhere = !tabs.includes(props.current)
  return (
    <>
      <header className="sticky top-0 z-40 flex h-13 items-center gap-2.5 border-b border-line bg-white/90 px-4 backdrop-blur-md lg:hidden">
        <Link to="/" aria-label="Mizon" className="shrink-0">
          <Mark className="size-7" />
        </Link>
        <p className="min-w-0 flex-1 truncate text-[1rem] font-semibold text-ink">{t(`ws.view.${props.current}`)}</p>
        <Link
          to={`/w/${props.id}/run`}
          aria-label={t('ws.nav.run')}
          title={t('ws.nav.run')}
          className="grid size-10 place-items-center rounded-full text-quiet transition-colors hover:bg-frost hover:text-ink"
        >
          <CirclePlay className="size-5" strokeWidth={1.75} aria-hidden="true" />
        </Link>
      </header>

      <nav
        aria-label={t('ws.nav.main')}
        className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md lg:hidden"
      >
        <ul className="mx-auto grid max-w-[32rem] grid-cols-6">
          {tabs.map((view, index) => {
            const Icon = VIEW_ICONS[view]
            const active = props.current === view
            const tab = (
              <li key={view}>
                <Link
                  to={viewPath(props.id, view)}
                  aria-current={active ? 'page' : undefined}
                  className={cn('relative flex h-[3.75rem] flex-col items-center justify-center gap-0.5 px-0.5', active ? 'text-brand-ink' : 'text-quiet')}
                >
                  <span className={cn('relative grid h-7 w-12 place-items-center rounded-full transition-colors', active && 'bg-brand-wash')}>
                    <Icon className="size-[1.3rem]" strokeWidth={active ? 2 : 1.75} aria-hidden="true" />
                    {view === 'actions' && waitingNow > 0 && (
                      <span className="figure absolute -top-1 right-0 grid min-w-[1.1rem] place-items-center rounded-full bg-brand px-1 text-[0.66rem] leading-[1.1rem] font-semibold text-on-brand">
                        {waitingNow}
                      </span>
                    )}
                  </span>
                  <span className={cn('max-w-full truncate text-[0.64rem] leading-[1.25] tracking-[-0.01em]', active ? 'font-semibold' : 'font-medium')}>{t(`ws.tab.${view}`)}</span>
                </Link>
              </li>
            )
            // The middle of the bar: the raised button. A person adds an expense; a business
            // speaks to its accountant.
            if (index !== 2) return tab
            const business = props.workspace?.kind === 'business'
            return [
              <li key="center" className="relative flex justify-center">
                <Link
                  to={business ? viewPath(props.id, 'ledger') : `${viewPath(props.id, 'overview')}?add=1`}
                  aria-label={t(business ? 'ws.tab.speak' : 'ws.tab.add')}
                  className="absolute -top-5 grid size-[3.6rem] place-items-center rounded-full bg-brand text-on-brand shadow-[0_12px_26px_-8px_rgb(20_99_255/0.7)] ring-4 ring-white transition-transform active:scale-95"
                >
                  {business ? <Mic className="size-6" aria-hidden="true" /> : <Plus className="size-7" aria-hidden="true" />}
                </Link>
              </li>,
              tab,
            ]
          })}
          <li>
            <button
              type="button"
              onClick={() => setOpen(true)}
              aria-expanded={open}
              className={cn('flex h-[3.75rem] w-full flex-col items-center justify-center gap-0.5 px-1', elsewhere ? 'text-brand-ink' : 'text-quiet')}
            >
              <span className={cn('grid h-7 w-12 place-items-center rounded-full', elsewhere && 'bg-brand-wash')}>
                <Menu className="size-[1.3rem]" strokeWidth={elsewhere ? 2 : 1.75} aria-hidden="true" />
              </span>
              <span className={cn('text-[0.68rem] leading-[1.25]', elsewhere ? 'font-semibold' : 'font-medium')}>{t('ws.tab.more')}</span>
            </button>
          </li>
        </ul>
      </nav>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" showCloseButton={false} className="w-[18rem] max-w-[86vw] gap-0 border-r border-line bg-white p-0 data-[side=left]:w-[18rem]">
          <SheetTitle className="sr-only">{t('ws.nav.main')}</SheetTitle>
          <SheetClose
            aria-label={t('ws.nav.close')}
            className="absolute top-4 right-3 z-10 grid size-9 place-items-center rounded-full text-quiet transition-colors hover:bg-frost hover:text-ink"
          >
            <X className="size-4.5" strokeWidth={1.75} aria-hidden="true" />
          </SheetClose>
          <NavBody {...props} onNavigate={() => setOpen(false)} />
        </SheetContent>
      </Sheet>
    </>
  )
}
