// One business, kept fresh. Every screen under /b/:id reads it through these hooks.

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useOutletContext, useParams } from 'react-router-dom'
import { api, type BusinessView, type LatLon, type Scenario, type ScenarioName, type Site } from './api'
import { useBusinessEvents } from './events'
import { useLang } from './i18n'

export function useBusinessId(): string {
  return useParams().id as string
}

export function useBusiness(id: string) {
  return useQuery({ queryKey: ['business', id], queryFn: () => api.business(id) })
}

export function usePlan(id: string) {
  const lang = useLang()
  return useQuery({ queryKey: ['plan', id, lang], queryFn: () => api.plan(id, lang) })
}

export function useMarket(id: string) {
  const lang = useLang()
  return useQuery({ queryKey: ['market', id, lang], queryFn: () => api.market(id, lang) })
}

/** The owner's spot on the map and what is around it. Keeps the old answer while a new one loads. */
export function useSite(id: string, radius: number) {
  const lang = useLang()
  return useQuery({
    queryKey: ['site', id, lang, radius],
    queryFn: () => api.site(id, lang, radius),
    placeholderData: keepPreviousData,
    retry: 1,
  })
}

/** Saves the owner's point; the answer is the facts around the new point. */
export function useSetPoint(id: string, radius: number) {
  const lang = useLang()
  const client = useQueryClient()
  return useMutation({
    mutationFn: (point: LatLon) => api.setPoint(id, point, lang, radius),
    onSuccess: (site: Site) => {
      client.setQueryData(['site', id, lang, radius], site)
      void client.invalidateQueries({ queryKey: ['site', id], predicate: (q) => q.queryKey[3] !== radius })
      void client.invalidateQueries({ queryKey: ['business', id] })
      void client.invalidateQueries({ queryKey: ['plan', id] })
    },
  })
}

/** Refetches whatever the server says has changed. Mounted once, in the workspace shell. */
export function useLiveBusiness(id: string): void {
  const client = useQueryClient()
  useBusinessEvents(id, (event) => {
    if (event.type === 'results.updated') {
      void client.invalidateQueries({ queryKey: ['business', id] })
      void client.invalidateQueries({ queryKey: ['plan', id] })
    } else if (event.type === 'plan.section_saved' || event.type === 'fact.recorded') {
      void client.invalidateQueries({ queryKey: ['plan', id] })
    } else if (event.type === 'site.updated') {
      void client.invalidateQueries({ queryKey: ['site', id] })
      void client.invalidateQueries({ queryKey: ['plan', id] })
    } else if (event.type === 'chat.message' || event.type === 'run.finished') {
      void client.invalidateQueries({ queryKey: ['chat', id] })
    }
  })
}

/**
 * Changes any part of the inputs, for example
 * `patch.mutate({ assumptions: { monthly_rent: 12_000_000 } })`.
 * The server recalculates everything and the new numbers replace the old ones everywhere.
 */
export function usePatchInputs(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (patch: unknown) => api.patchInputs(id, patch),
    onSuccess: (view: BusinessView) => {
      client.setQueryData(['business', id], view)
      void client.invalidateQueries({ queryKey: ['plan', id] })
    },
  })
}

export function scenario(view: BusinessView, name: ScenarioName): Scenario {
  return view.results.model.scenarios.find((s) => s.name === name) as Scenario
}

/** The business a workspace page is showing. Always loaded: the shell waits for it. */
export function useView(): BusinessView {
  return useOutletContext<BusinessView>()
}
