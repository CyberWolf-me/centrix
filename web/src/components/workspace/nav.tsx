// The workspace's sidebar: the logo, whose money this is, the views as a list with thin icons,
// the review to watch again, and at the foot the language and Mizon's voice. On a phone the
// same list slides out from a slim top bar.

import {
  ArrowLeftRight,
  BookOpenText,
  CirclePlay,
  HandCoins,
  LayoutDashboard,
  LineChart,
  Menu,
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
                      <span className="figure grid min-w-5 place-items-center rounded-full bg-brand px-1.5 text-[0.72rem] font-semibold text-ink">{open}</span>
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

/** The phone's slim top bar: the menu, the mark and the view on screen; the drawer it opens. */
export function WorkspaceMobileBar(props: { id: string; workspace: WorkspaceData | undefined; current: WorkspaceView }) {
  const { t } = useTranslation()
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
          aria-label={t('ws.nav.menu')}
          aria-expanded={open}
          className="grid size-10 place-items-center rounded-full text-ink transition-colors hover:bg-frost"
        >
          <Menu className="size-5" strokeWidth={1.75} aria-hidden="true" />
        </button>
        <Link to="/" aria-label="Mizon" className="shrink-0">
          <Mark className="size-7" />
        </Link>
        <span aria-hidden="true" className="mx-1 h-5 w-px bg-line" />
        <p className="min-w-0 flex-1 truncate text-[0.95rem] font-semibold text-ink">{t(`ws.view.${props.current}`)}</p>
      </header>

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
