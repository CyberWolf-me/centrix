// The adviser writes in a very small slice of markdown: paragraphs, "- " bullets and **bold**.
// This turns exactly that into elements; anything else is shown as the plain text it is.

import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

type Piece = { kind: 'p'; text: string } | { kind: 'ul'; items: string[] }

function parse(markdown: string): Piece[] {
  const pieces: Piece[] = []
  for (const chunk of markdown.replace(/\r\n/g, '\n').split(/\n\s*\n/)) {
    let words: string[] = []
    let items: string[] | null = null
    const flushWords = () => {
      if (words.length) pieces.push({ kind: 'p', text: words.join(' ') })
      words = []
    }
    const flushItems = () => {
      if (items?.length) pieces.push({ kind: 'ul', items })
      items = null
    }
    for (const raw of chunk.split('\n')) {
      const line = raw.trim()
      if (!line) continue
      const bullet = /^[-*•]\s+(.*)$/.exec(line)
      if (bullet) {
        flushWords()
        items = items ?? []
        items.push(bullet[1])
      } else if (items && /^\s{2,}/.test(raw)) {
        // A wrapped bullet line continues the bullet above it.
        items[items.length - 1] += ' ' + line
      } else {
        flushItems()
        words.push(line)
      }
    }
    flushWords()
    flushItems()
  }
  return pieces
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4 ? (
      <strong key={index} className="font-semibold text-ink">
        {part.slice(2, -2)}
      </strong>
    ) : (
      part
    ),
  )
}

export function Markdown({
  text,
  fix = (value) => value,
  className,
}: {
  text: string
  /** Applied to every piece of text, e.g. Uzbek apostrophe tidying. */
  fix?: (value: string) => string
  className?: string
}) {
  return (
    <div className={cn('space-y-4', className)}>
      {parse(text).map((piece, index) =>
        piece.kind === 'p' ? (
          <p key={index}>{inline(fix(piece.text))}</p>
        ) : (
          <ul key={index} className="space-y-2">
            {piece.items.map((item, i) => (
              <li key={i} className="relative pl-5">
                <span
                  aria-hidden="true"
                  className="absolute left-0.5 top-[0.72em] size-1.5 rounded-full bg-brand"
                />
                {inline(fix(item))}
              </li>
            ))}
          </ul>
        ),
      )}
    </div>
  )
}
