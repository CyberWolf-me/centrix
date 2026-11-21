// Where each plan section lives on the page, and which one the reader is looking at.

import { useEffect, useState } from 'react'

export const anchor = (id: string) => `plan-${id}`

/** Which section's heading was passed last while scrolling down. */
export function useSectionInView(ids: string[]): string | null {
  const [current, setCurrent] = useState<string | null>(ids[0] ?? null)
  const key = ids.join('|')
  useEffect(() => {
    const list = key ? key.split('|') : []
    let frame = 0
    const measure = () => {
      frame = 0
      const line = Math.min(220, window.innerHeight * 0.3)
      let found = list[0] ?? null
      for (const id of list) {
        const element = document.getElementById(anchor(id))
        if (element && element.getBoundingClientRect().top <= line) found = id
      }
      // At the very bottom the last section is the one being read, however short it is.
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) {
        found = list[list.length - 1] ?? found
      }
      setCurrent(found)
    }
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(measure)
    }
    measure()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      cancelAnimationFrame(frame)
    }
  }, [key])
  return current
}

/** Scrolls to a section and moves keyboard focus to its heading. */
export function goTo(id: string, still: boolean) {
  const target = document.getElementById(anchor(id))
  if (!target) return
  target.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' })
  const heading = target.querySelector<HTMLElement>('[data-heading]')
  heading?.focus({ preventScroll: true })
}
