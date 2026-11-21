// One workspace (someone's own money, or a running business), kept fresh. Every screen under
// /w/:id reads it through these hooks.

import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext, useParams } from 'react-router-dom'
import type { Lang } from './api'
import { useBusinessEvents } from './events'
import { useLang } from './i18n'
import { actionIn, moneyApi, proposalIn, type Proposal, type Workspace } from './money'

export const PERSONAL_VIEWS = ['overview', 'spending', 'savings', 'loans', 'taxes', 'ledger', 'actions'] as const
export const BUSINESS_VIEWS = ['overview', 'cashflow', 'ledger', 'taxes', 'loans', 'actions'] as const
export type WorkspaceView = (typeof PERSONAL_VIEWS)[number] | (typeof BUSINESS_VIEWS)[number]

/** A category of the fixed list, named in the language on screen. */
export interface Category {
  id: string
  name: string
  icon: string
}

/** What the server sends, with the parts newer than the shared type. */
export type WorkspaceData = Workspace & { categories?: Category[] }

export function viewsOf(workspace: Pick<Workspace, 'kind'> | undefined): readonly WorkspaceView[] {
  return workspace?.kind === 'business' ? BUSINESS_VIEWS : PERSONAL_VIEWS
}

export function useWorkspaceId(): string {
  return useParams().id as string
}

export function useWorkspace(id: string) {
  const lang = useLang()
  return useQuery({
    queryKey: ['workspace', id, lang],
    queryFn: () => moneyApi.workspace(id, lang) as Promise<WorkspaceData>,
    // A change of language shows at once: what is on screen stays, in the new language's
    // words (every proposal and action carries them), while the rest is asked again.
    placeholderData: keepPreviousData,
    select: (data) => ({
      ...data,
      proposals: data.proposals.map((p) => proposalIn(p, lang)),
      actions: data.actions.map((a) => actionIn(a, lang)),
    }),
  })
}

/** The workspace the shell loaded, for the views inside it. */
export function useWorkspaceData(): WorkspaceData {
  return useOutletContext<WorkspaceData>()
}

const CHANGES = new Set([
  'proposal.created',
  'proposal.updated',
  'action.started',
  'action.finished',
  'action.undone',
  'ledger.entry_added',
  'bank.updated',
  'run.finished',
])

/** Refetches the workspace when the server says something in it changed. Mounted once, in the shell. */
export function useLiveWorkspace(id: string): void {
  const client = useQueryClient()
  useBusinessEvents<{ type: string }>(id, (event) => {
    if (!CHANGES.has(event.type)) return
    void client.invalidateQueries({ queryKey: ['workspace', id] })
    if (event.type === 'ledger.entry_added') void client.invalidateQueries({ queryKey: ['transactions', id] })
  })
}

export function useRefreshWorkspace(id: string): () => void {
  const client = useQueryClient()
  return () => {
    void client.invalidateQueries({ queryKey: ['workspace', id] })
    void client.invalidateQueries({ queryKey: ['transactions', id] })
  }
}

export function categoryName(workspace: WorkspaceData, id: string): string {
  return workspace.categories?.find((item) => item.id === id)?.name ?? id.replaceAll('_', ' ')
}


/** "5 Dec" in the language on screen; the year only when asked. */
const MONTHS: Record<Lang, string[]> = {
  uz: ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'],
  ru: ['янв.', 'февр.', 'марта', 'апр.', 'мая', 'июня', 'июля', 'авг.', 'сент.', 'окт.', 'нояб.', 'дек.'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
}

/** "20-noy", "20 нояб.", "20 Nov"; with `year`, "20-noy 2026". Browsers have no Uzbek month names. */
export function shortDate(iso: string | null | undefined, lang: Lang, year = false): string {
  if (!iso) return ''
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  if (!y || !m || !d || m > 12) return iso
  const month = MONTHS[lang][m - 1]
  const day = lang === 'uz' ? `${d}-${month}` : `${d} ${month}`
  return year ? `${day} ${y}` : day
}

/** Proposals still waiting for an answer, the ones worth most first. */
export function waiting(proposals: Proposal[]): Proposal[] {
  return proposals.filter((item) => item.status === 'proposed').sort((a, b) => b.impact_yearly - a.impact_yearly)
}

/** The display name in the profile, if any. */
export function profileName(workspace: WorkspaceData): string {
  return (workspace.profile as { name?: string } | null)?.name?.trim() ?? ''
}
