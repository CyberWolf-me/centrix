// Data the landing page shows about the worked example. Every figure comes from the server:
// the calculators for money, the open-map count for competitors.

import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, startApi, type Scenario } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { launch, SAMPLE, SAMPLE_DRAFT } from './sample'

/** The worked example worked out by the server's calculators. */
export function useSamplePreview() {
  return useQuery({
    queryKey: ['preview', 'sample'],
    queryFn: ({ signal }) => api.preview(SAMPLE_DRAFT, signal),
    staleTime: Infinity,
  })
}

export function useSampleFigures(): { expected: Scenario | null; competitors: number | null } {
  const lang = useLang()
  const preview = useSamplePreview()
  const around = useQuery({
    queryKey: ['around', SAMPLE.type, SAMPLE.point, lang],
    queryFn: ({ signal }) => startApi.around(SAMPLE.type, SAMPLE.point, lang, signal),
    staleTime: Infinity,
  })
  const expected = preview.data?.results.model.scenarios.find((s) => s.name === 'expected') ?? null
  return { expected, competitors: around.data?.competitors?.count ?? null }
}

/** One click: the example café is created, its plan started, and the research screen opens. */
export function useOpenSample() {
  const lang = useLang()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: () => launch(SAMPLE_DRAFT, SAMPLE.point, lang),
    onSuccess: (id) => navigate(`/b/${id}/run`),
  })
}

export function useDebounced<T>(value: T, delay: number): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return settled
}

/** True for a moment after `key` changes: for short reactions such as a happy hop. */
export function usePulse(key: unknown, ms = 1600): boolean {
  const [on, setOn] = useState(false)
  const [last, setLast] = useState(key)
  if (key !== last) {
    setLast(key)
    setOn(true)
  }
  useEffect(() => {
    if (!on) return
    const timer = setTimeout(() => setOn(false), ms)
    return () => clearTimeout(timer)
  }, [on, ms])
  return on
}
