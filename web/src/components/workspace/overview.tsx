// The first view. A person sees the month against the salary; a business sees its dashboard,
// or, before any money is in, Centrix asking to start.

import { ArrowRight, LayoutDashboard } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Centrix, CentrixSays } from '@/components/brand/centrix'
import { profileName, useWorkspaceData } from '@/lib/workspace'
import BusinessHome from './business'
import Month from './month'
import { ViewHead } from './parts'

export default function Overview() {
  const { t } = useTranslation()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const name = profileName(workspace)

  if (workspace.kind !== 'business') return <Month />
  if (workspace.summary || workspace.run) return <BusinessHome />

  return (
    <>
      <ViewHead icon={<LayoutDashboard strokeWidth={1.75} />} kicker={t('ws.over.kicker')} title={name ? t('ws.over.title', { name }) : t('ws.over.title.plain')} lead={t('ws.over.lead')} />
      <div className="flex flex-wrap items-end gap-4">
        <Centrix mood="idle" size={110} look="right" />
        <CentrixSays tail="left" className="mb-8 max-w-[26rem]">
          {t('ws.over.empty')}
          <Link to={`/w/${id}/run`} className="mt-3 flex w-fit items-center gap-2 rounded-full bg-brand px-4 py-2 text-[0.92rem] font-semibold text-on-brand hover:bg-brand-hover">
            {t('ws.over.start')}
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        </CentrixSays>
      </div>
    </>
  )
}
