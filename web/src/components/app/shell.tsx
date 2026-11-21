import { useMutation } from '@tanstack/react-query'
import { Suspense, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Outlet, useNavigate } from 'react-router-dom'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { TooltipProvider } from '@/components/ui/tooltip'
import { api, ApiError } from '@/lib/api'
import { MobileBar, Sidebar } from '@/components/report/sidebar'
import { useBusiness, useBusinessId, useLiveBusiness } from '@/lib/business'
import { forgetBusiness, rememberBusiness } from '@/lib/recent'
import { cn } from '@/lib/utils'
import { Notice, PageError, PageLoading } from './parts'

/** A quiet link that, after one clear question, removes everything stored for this business. */
export function DeleteData({ id, className }: { id: string; className?: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const remove = useMutation({
    mutationFn: () => api.deleteBusiness(id),
    onSuccess: () => {
      forgetBusiness(id)
      navigate('/')
    },
  })

  return (
    <Dialog>
      <DialogTrigger className={cn('rounded text-[0.82rem] underline underline-offset-4 transition-colors', className)}>
        {t('app.delete')}
      </DialogTrigger>
      <DialogContent showCloseButton={false} className="rounded-[22px] p-6">
        <DialogHeader>
          <DialogTitle className="font-heading text-xl text-ink">{t('app.delete.title')}</DialogTitle>
          <DialogDescription className="text-[0.95rem] leading-relaxed text-quiet">{t('app.delete.text')}</DialogDescription>
        </DialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-loss">
            {t('app.delete.failed')}
          </p>
        )}
        <DialogFooter>
          <DialogClose className="h-11 rounded-full border border-line px-5 text-sm font-medium text-ink transition-colors hover:bg-muted">
            {t('app.delete.cancel')}
          </DialogClose>
          <button
            type="button"
            onClick={() => remove.mutate()}
            disabled={remove.isPending}
            className="h-11 rounded-full bg-loss px-5 text-sm font-semibold text-white transition-colors hover:bg-[#c93a3f] disabled:opacity-60"
          >
            {t('app.delete.confirm')}
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** The frame around a business's report: the sidebar (a drawer on a phone) and one view at a time. */
export default function Shell() {
  const { t } = useTranslation()
  const id = useBusinessId()
  useLiveBusiness(id)
  const business = useBusiness(id)
  const view = business.data
  const missing = business.error instanceof ApiError && business.error.status === 404

  // The switcher lists the businesses opened in this browser; one that is gone leaves it.
  useEffect(() => {
    if (view) rememberBusiness(id)
    else if (missing) forgetBusiness(id)
  }, [id, view, missing])

  return (
    // Pages inside may use tooltips; they share one provider.
    <TooltipProvider>
      <div className="relative min-h-dvh bg-frost lg:flex">
        <a href="#main" className="skip-link not-focus-visible:shadow-none">
          {t('common.skip')}
        </a>
        <Sidebar view={view} />
        <MobileBar view={view} />

        <div className="relative min-w-0 flex-1">
          <div aria-hidden="true" className="dotgrid pointer-events-none absolute inset-x-0 top-0 h-[30rem] [mask-image:linear-gradient(to_bottom,#000,transparent)]" />
          <main id="main" className="@container relative mx-auto w-full max-w-[76rem] px-4 pb-36 pt-6 sm:px-8 sm:pt-8 lg:px-10 lg:pt-10">
            {view ? (
              <Suspense fallback={<PageLoading />}>
                <Outlet context={view} />
              </Suspense>
            ) : missing ? (
              <Notice level="warning">
                <p>{t('common.notFound')}</p>
                <Link to="/" className="mt-2 inline-block font-medium text-brand-ink underline underline-offset-4">
                  {t('common.toStart')}
                </Link>
              </Notice>
            ) : business.isError ? (
              <PageError onRetry={() => void business.refetch()} />
            ) : (
              <PageLoading />
            )}
          </main>
        </div>
      </div>
    </TooltipProvider>
  )
}
