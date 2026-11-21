// The workspace after a review: the sidebar (a drawer on a phone) and one view at a time.
// /w/:id is the overview; /w/:id/spending, /savings, /loans, /taxes, /ledger, /cashflow,
// /actions are the other views.

import { lazy, Suspense, useEffect, type ComponentType } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, Outlet, useLocation, useParams } from 'react-router-dom'
import { Notice, PageError, PageLoading } from '@/components/app/parts'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AskBar } from '@/components/workspace/ask'
import { WorkspaceMobileBar, WorkspaceSidebar } from '@/components/workspace/nav'
import { ApiError } from '@/lib/api'
import { rememberWorkspace } from '@/lib/last'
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
