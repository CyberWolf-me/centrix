// Watermelon UI "command-search" (MIT), reshaped into a combobox on Centrix's tokens: a text
// field whose results drop down in sections, with keyboard navigation and a gliding highlight.

import { AnimatePresence, LayoutGroup, motion } from 'motion/react'
import { useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface CommandItem {
  id: string
  title: string
  section: string
  icon?: ReactNode
  hint?: string
}

export function CommandSearch({
  items,
  query,
  onQuery,
  onPick,
  label,
  placeholder,
  icon,
  empty,
  className,
}: {
  items: CommandItem[]
  query: string
  onQuery: (query: string) => void
  onPick: (item: CommandItem) => void
  label: string
  placeholder: string
  icon?: ReactNode
  /** Shown when something is typed and nothing matches. */
  empty?: string
  className?: string
}) {
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const shown = open && query.trim().length >= 2

  const sections = useMemo(() => {
    const groups = new Map<string, CommandItem[]>()
    for (const item of items) groups.set(item.section, [...(groups.get(item.section) ?? []), item])
    return [...groups.entries()]
  }, [items])

  const choose = (item: CommandItem | undefined) => {
    if (!item) return
    onPick(item)
    setOpen(false)
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' && items.length) {
      event.preventDefault()
      setOpen(true)
      setActive((prev) => (prev + 1) % items.length)
    } else if (event.key === 'ArrowUp' && items.length) {
      event.preventDefault()
      setActive((prev) => (prev - 1 + items.length) % items.length)
    } else if (event.key === 'Enter' && shown && items[active]) {
      event.preventDefault()
      choose(items[active])
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div className={cn('relative', className)}>
      <div className="flex h-full items-center gap-2.5">
        {icon && <span className="shrink-0 text-quiet">{icon}</span>}
        <input
          ref={input}
          role="combobox"
          aria-label={label}
          aria-expanded={shown}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={shown && items[active] ? `${id}-${items[active].id}` : undefined}
          autoComplete="off"
          spellCheck={false}
          value={query}
          placeholder={placeholder}
          onChange={(event) => {
            onQuery(event.target.value)
            setActive(0)
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKeyDown}
          className="h-full min-w-0 flex-1 bg-transparent text-[1rem] font-medium text-ink outline-none placeholder:font-normal placeholder:text-quiet/80"
        />
      </div>

      <AnimatePresence>
        {shown && (
          <motion.div
            id={`${id}-list`}
            role="listbox"
            aria-label={label}
            initial={{ opacity: 0, y: -6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -4, scale: 0.98 }}
            transition={{ type: 'tween', ease: 'easeOut', duration: 0.15 }}
            className="absolute top-[calc(100%+0.6rem)] right-0 left-0 z-50 max-h-80 origin-top overflow-y-auto rounded-2xl border border-line bg-white p-1.5 shadow-[0_32px_64px_-24px_rgb(13_27_42/0.35)]"
          >
            {items.length === 0 ? (
              <p className="px-3 py-4 text-center text-[0.9rem] text-quiet">{empty}</p>
            ) : (
              <LayoutGroup id={id}>
                {sections.map(([section, list]) => (
                  <div key={section} className="py-1">
                    <p className="px-3 pt-1 pb-1.5 text-[0.7rem] font-semibold tracking-[0.08em] text-quiet uppercase">{section}</p>
                    {list.map((item) => {
                      const index = items.indexOf(item)
                      const on = index === active
                      return (
                        <div
                          key={item.id}
                          id={`${id}-${item.id}`}
                          role="option"
                          aria-selected={on}
                          onMouseEnter={() => setActive(index)}
                          onMouseDown={(event) => {
                            event.preventDefault()
                            choose(item)
                          }}
                          className="relative flex cursor-pointer items-center justify-between gap-3 rounded-xl px-3 py-2.5"
                        >
                          {on && (
                            <motion.span
                              layoutId="row"
                              transition={{ type: 'spring', stiffness: 500, damping: 38 }}
                              className="absolute inset-0 rounded-xl bg-brand-wash"
                            />
                          )}
                          <span className="relative flex min-w-0 items-center gap-3">
                            {item.icon && <span className={cn('shrink-0', on ? 'text-brand-ink' : 'text-quiet')}>{item.icon}</span>}
                            <span className="truncate text-[0.95rem] font-medium text-ink">{item.title}</span>
                          </span>
                          {item.hint && <span className="relative shrink-0 text-[0.8rem] text-quiet">{item.hint}</span>}
                        </div>
                      )
                    })}
                  </div>
                ))}
              </LayoutGroup>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
