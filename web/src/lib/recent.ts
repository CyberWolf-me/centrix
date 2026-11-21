// The businesses opened in this browser, newest first, for the report's business switcher.
// Only ids are kept; names come from the server. Storage may be refused (private windows):
// then the list is simply the business on screen.

import { useSyncExternalStore } from 'react'

const KEY = 'centrix.businesses'
const MAX = 12
const listeners = new Set<() => void>()
let cache: string[] | null = null

function read(): string[] {
  if (cache) return cache
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    cache = Array.isArray(raw) ? raw.filter((item): item is string => typeof item === 'string' && item.length > 0) : []
  } catch {
    cache = []
  }
  return cache
}

function write(ids: string[]) {
  cache = ids
  try {
    localStorage.setItem(KEY, JSON.stringify(ids))
  } catch {
    // Kept for this visit only.
  }
  for (const listener of listeners) listener()
}

/** Puts a business at the top of the list. */
export function rememberBusiness(id: string) {
  const ids = read()
  if (ids[0] === id) return
  write([id, ...ids.filter((item) => item !== id)].slice(0, MAX))
}

/** Drops a business that was deleted or no longer exists. */
export function forgetBusiness(id: string) {
  const ids = read()
  if (ids.includes(id)) write(ids.filter((item) => item !== id))
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function useRecentBusinesses(): string[] {
  return useSyncExternalStore(subscribe, read, () => [])
}
