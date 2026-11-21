// The workspace after a review: the sidebar (a drawer on a phone) and one view at a time.
// /w/:id is the overview; /w/:id/spending, /savings, /loans, /taxes, /ledger, /cashflow,
// /actions are the other views.

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Languages } from 'lucide-react'
import { lazy, Suspense, useEffect, useRef, type ComponentType } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { Notice, PageError, PageLoading } from '@/components/app/parts'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AskBar } from '@/components/workspace/ask'
import { WorkspaceMobileBar, WorkspaceSidebar } from '@/components/workspace/nav'
import { ApiError } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { rememberWorkspace } from '@/lib/last'
import { moneyApi } from '@/lib/money'
import { useLiveWorkspace, useWorkspace, useWorkspaceData, useWorkspaceId, viewsOf, type WorkspaceView } from '@/lib/workspace'

const VIEWS: Record<WorkspaceView, ComponentType> = {
  overview: lazy(() => import('@/components/workspace/overview')),
  spending: lazy(() => import('@/components/workspace/spending')),
  savings: lazy(() => import('@/components/workspace/savings')),
  loans: lazy(() => import('@/components/workspace/loans')),
  taxes: lazy(() => import('@/components/workspace/taxes')),
  ledger: lazy(() => import('@/components/workspace/ledger')),
  cashflow: lazy(() => import('@/components/workspace/cashflow')),
  actions: lazy(() => import('@/components/workspace/actions')),
}

function currentView(section: string | undefined): WorkspaceView {
  return section && section in VIEWS ? (section as WorkspaceView) : 'overview'
}

/** The view named in the address, if this kind of workspace has it. */
export function WorkspaceSection() {
  const workspace = useWorkspaceData()
  const { section } = useParams()
  const view = currentView(section)
  if ((section && !(section in VIEWS)) || !viewsOf(workspace).includes(view)) return <Navigate to={`/w/${workspace.id}`} replace />
  const View = VIEWS[view]
  return <View />
}

/** The review's words stay in the language it was made in. When the screen is in another one,
 * a review that costs nothing to make again (`free`: a recorded one, or one made by the
 * calculators alone) is quietly made again in the screen's language; for a live AI review one
 * line says so and offers it. */
function LanguageNote({ id, written, free }: { id: string; written: 'uz' | 'ru' | 'en'; free: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const client = useQueryClient()
  const redo = useMutation({
    mutationFn: () => moneyApi.startRun(id, lang, true),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['workspace', id] })
      void navigate(`/w/${id}/run`)
    },
  })
  // Quietly: the same review, finished at once, and the page shows it in place.
  const rewrite = useMutation({
    mutationFn: async () => {
      await moneyApi.startRun(id, lang, true)
      await moneyApi.skipRun(id)
      for (let i = 0; i < 60; i++) {
        const { run } = await moneyApi.latestRun(id)
        if (!run || run.status !== 'running') break
        await new Promise((resolve) => setTimeout(resolve, 300))
      }
      await client.invalidateQueries({ queryKey: ['workspace', id] })
    },
  })
  const tried = useRef<string | null>(null)
  const { mutate: rewriteNow } = rewrite
  useEffect(() => {
    if (written === lang || !free || tried.current === lang) return
    tried.current = lang
    rewriteNow()
  }, [written, lang, free, rewriteNow])
  if (written === lang) return null
  if (free && !rewrite.isError)
    return (
      <p role="status" className="mb-4 flex items-center gap-3 rounded-[14px] border border-line bg-white px-4 py-2.5 text-[0.88rem] text-quiet shadow-card">
        <Languages className="size-4 shrink-0 animate-pulse text-violet-ink" aria-hidden="true" />
        <span className="first-letter:uppercase">{t('ws.lang.redoing', { in: t(`ws.lang.in.${lang}`) })}</span>
      </p>
    )
  return (
    <p className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-[14px] border border-line bg-white px-4 py-2.5 text-[0.88rem] text-quiet shadow-card">
      <Languages className="size-4 shrink-0 text-violet-ink" aria-hidden="true" />
      <span className="min-w-0 flex-1 basis-48">{t('ws.lang.note', { in: t(`ws.lang.in.${written}`) })}</span>
      <button
        type="button"
        onClick={() => redo.mutate()}
        disabled={redo.isPending}
        className="inline-flex h-9 items-center rounded-full bg-ink px-3.5 text-[0.84rem] font-semibold text-white transition-colors first-letter:uppercase hover:bg-ink-soft disabled:opacity-60"
      >
        {t('ws.lang.redo', { in: t(`ws.lang.in.${lang}`) })}
      </button>
    </p>
  )
}

export default function Workspace() {
  const { t } = useTranslation()
  const id = useWorkspaceId()
  // The view is named by the child route; the shell reads it from the address.
  const section = useLocation().pathname.split('/')[3]
  useLiveWorkspace(id)
  const query = useWorkspace(id)
  const workspace = query.data
  const missing = query.error instanceof ApiError && query.error.status === 404
  const current = currentView(section)
  const kind = workspace?.kind === 'business' ? 'business' : workspace ? 'personal' : null
  // The way in offers to continue here next time.
  useEffect(() => {
    if (kind) rememberWorkspace({ id, kind })
  }, [id, kind])

  return (
    <TooltipProvider>
      <div className="relative min-h-dvh bg-frost lg:flex">
        <a href="#main" className="skip-link not-focus-visible:shadow-none">
          {t('common.skip')}
        </a>
        <WorkspaceSidebar id={id} workspace={workspace} current={current} />
        <WorkspaceMobileBar id={id} workspace={workspace} current={current} />

        <div className="relative min-w-0 flex-1">
          <div aria-hidden="true" className="dotgrid pointer-events-none absolute inset-x-0 top-0 h-[30rem] [mask-image:linear-gradient(to_bottom,#000,transparent)]" />
          <main id="main" className="@container relative mx-auto w-full max-w-[76rem] px-4 pt-5 pb-44 sm:px-8 sm:pt-8 lg:px-10 lg:pt-10 lg:pb-40">
            {workspace ? (
              <Suspense fallback={<PageLoading />}>
                {workspace.run && workspace.run.status !== 'running' && workspace.proposals.length > 0 && <LanguageNote id={id} written={workspace.run.language ?? workspace.language} free={Boolean(workspace.run.replay) || workspace.run.mode === 'example'} />}
                <Outlet context={workspace} />
              </Suspense>
            ) : missing ? (
              <Notice level="warning">
                <p>{t('ws.missing')}</p>
                <Link to="/" className="mt-2 inline-block font-medium text-brand-ink underline underline-offset-4">
                  {t('common.toStart')}
                </Link>
              </Notice>
            ) : query.isError ? (
              <PageError onRetry={() => void query.refetch()} />
            ) : (
              <PageLoading />
            )}
          </main>
          {workspace && current !== 'ledger' && <AskBar id={id} kind={workspace.kind === 'business' ? 'business' : 'personal'} />}
        </div>
      </div>
    </TooltipProvider>
  )
}
