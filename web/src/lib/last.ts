// The workspace this device opened last, so the way in can offer "Continue". Only the id and the
// kind are kept, in this browser; nothing about the money itself.

const KEY = 'centrix.last'

export interface LastWorkspace {
  id: string
  kind: 'personal' | 'business'
}

export function lastWorkspace(): LastWorkspace | null {
  try {
    const value = JSON.parse(localStorage.getItem(KEY) ?? 'null') as LastWorkspace | null
    return value && typeof value.id === 'string' && (value.kind === 'personal' || value.kind === 'business') ? value : null
  } catch {
    return null
  }
}

export function rememberWorkspace(value: LastWorkspace): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(value))
  } catch {
    // Private mode or storage switched off: the way in simply does not offer "Continue".
  }
}

export function forgetWorkspace(): void {
  try {
    localStorage.removeItem(KEY)
  } catch {
    // Nothing to forget.
  }
}
