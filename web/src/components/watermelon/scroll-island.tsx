// Scroll Island, after Watermelon UI (MIT, registry.watermelon.sh/r/scroll-island), reworked for
// the report: it follows the window, names the section you are in, shows how far down the page
// you are, and opens into the list of sections. Ink and brand, no neutral greys.

import { AnimatePresence, motion, MotionConfig, useReducedMotion } from 'motion/react'
import { ChevronDown } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import useMeasure from 'react-use-measure'
import { cn } from '@/lib/utils'

export interface IslandItem {
  id: string
  title: string
  icon?: ReactNode
}

/** Which section the reader is in: the last one whose top has passed the upper part of the screen. */
export function useActiveSection(ids: string[], offset = 140): string {
  const [active, setActive] = useState(ids[0] ?? '')
  const key = ids.join('|')
  useEffect(() => {
    const list = key.split('|')
    let frame = 0
    const update = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        let current = list[0]
        for (const id of list) {
          const element = document.getElementById(id)
          if (element && element.getBoundingClientRect().top <= offset) current = id
        }
        // At the very bottom the last section is the one being read, however short it is.
        if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) current = list.at(-1) ?? current
        setActive(current)
      })
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [key, offset])
  return active
}

function useScrollProgress(): [number, boolean] {
  const [progress, setProgress] = useState(0)
  const [away, setAway] = useState(false)
  useEffect(() => {
    const update = () => {
      const span = document.documentElement.scrollHeight - window.innerHeight
      setProgress(span > 0 ? Math.min(100, Math.max(0, (window.scrollY / span) * 100)) : 0)
      setAway(window.scrollY > 72)
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])
  return [progress, away]
}

export function ScrollIsland({
  items,
  label,
  onPick,
  className,
}: {
  items: IslandItem[]
  /** The name of the navigation, for screen readers. */
  label: string
  /** Called with a section id; the island scrolls there itself when omitted. */
  onPick?: (id: string) => void
  className?: string
}) {
  const [open, setOpen] = useState(false)
  const [ref, bounds] = useMeasure({ offsetSize: true })
  const still = useReducedMotion()
  // On a phone the page header (logo, languages) sits where the island goes: show it once that has scrolled away.
  const [progress, away] = useScrollProgress()
  const active = useActiveSection(items.map((item) => item.id))
  const current = items.find((item) => item.id === active) ?? items[0]

  useEffect(() => {
    if (!open) return
    const close = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [open])

  const pick = (id: string) => {
    setOpen(false)
    if (onPick) onPick(id)
    else document.getElementById(id)?.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' })
  }

  return (
    <MotionConfig transition={still ? { duration: 0 } : { type: 'spring', bounce: 0.2, duration: 0.6 }}>
      <AnimatePresence>
        {open && (
          <motion.div
            key="veil"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-[44] bg-ink/25 backdrop-blur-[2px]"
            onClick={() => setOpen(false)}
          />
        )}
      </AnimatePresence>
      <nav
        aria-label={label}
        className={cn(
          'pointer-events-none fixed inset-x-0 top-3 z-[45] flex justify-center px-4 transition-[opacity,translate] duration-300',
          !away && !open && 'max-sm:-translate-y-3 max-sm:opacity-0 max-sm:[&_*]:pointer-events-none',
          className,
        )}
      >
        <motion.div
          className="pointer-events-auto overflow-hidden bg-ink text-white shadow-[0_18px_40px_-16px_rgb(7_17_28/0.6),0_0_0_1px_rgb(255_255_255/0.06)_inset]"
          initial={false}
          animate={{
            height: bounds.height > 0 ? bounds.height : 'auto',
            width: open ? 'min(22rem, calc(100vw - 2rem))' : 'min(17.5rem, calc(100vw - 2rem))',
            borderRadius: open ? 22 : 999,
          }}
        >
          <div ref={ref} className="w-full">
            <button
              type="button"
              aria-expanded={open}
              onClick={() => setOpen((value) => !value)}
              className="group flex h-12 w-full items-center gap-2.5 pl-2.5 pr-2 text-left outline-offset-[-4px]"
            >
              <span
                aria-hidden="true"
                className="relative size-7 shrink-0 rounded-full"
                style={{ background: `conic-gradient(var(--color-brand) ${progress}%, rgb(255 255 255 / 0.14) 0)` }}
              >
                <span className="absolute inset-[3px] grid place-items-center rounded-full bg-ink text-brand [&_svg]:size-3.5">
                  {current?.icon}
                </span>
              </span>
              <span className="min-w-0 flex-1 truncate text-[0.92rem] font-medium">{current?.title}</span>
              <motion.span animate={{ rotate: open ? 180 : 0 }} className="text-white/55 group-hover:text-white">
                <ChevronDown className="size-4.5" aria-hidden="true" />
              </motion.span>
              <span className="num rounded-full bg-white/10 px-2 py-0.5 text-[0.78rem] font-semibold text-white/85">
                {Math.round(progress)}%
              </span>
            </button>

            <AnimatePresence initial={false}>
              {open && (
                <motion.ul
                  key="list"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="border-t border-white/8 px-2 pb-2 pt-1.5"
                >
                  {items.map((item, index) => {
                    const here = item.id === active
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          aria-current={here ? 'location' : undefined}
                          onClick={() => pick(item.id)}
                          className={cn(
                            'flex w-full items-center gap-3 rounded-xl px-2.5 py-2.5 text-left text-[0.92rem] transition-colors',
                            here ? 'bg-white/10 text-white' : 'text-white/70 hover:bg-white/5 hover:text-white',
                          )}
                        >
                          <span
                            aria-hidden="true"
                            className={cn(
                              'grid size-7 shrink-0 place-items-center rounded-lg [&_svg]:size-4',
                              here ? 'bg-brand text-on-brand' : 'bg-white/8 text-white/70',
                            )}
                          >
                            {item.icon}
                          </span>
                          <span className="min-w-0 flex-1 truncate">{item.title}</span>
                          <span className="num text-[0.75rem] text-white/35">{String(index).padStart(2, '0')}</span>
                        </button>
                      </li>
                    )
                  })}
                </motion.ul>
              )}
            </AnimatePresence>
          </div>
        </motion.div>
      </nav>
    </MotionConfig>
  )
}
