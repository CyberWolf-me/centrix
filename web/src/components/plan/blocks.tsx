// The calculated parts of a plan section, typeset like a printed document.

import { CircleAlert, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import type { Block } from '@/lib/api'
import { cn } from '@/lib/utils'

type Fix = (text: string) => string

/** "Zararsizlik nuqtasi: kuniga 42,7 mijoz" reads best as a label with its value. */
const LABELLED = /^(.{3,90}?):\s+(.{1,48})$/

type Group = { kind: 'block'; block: Block } | { kind: 'facts'; items: [string, string][] }

/** Runs of short "label: value" text blocks become one ruled list. */
function group(blocks: Block[]): Group[] {
  const groups: Group[] = []
  for (const block of blocks) {
    const match = block.type === 'text' ? LABELLED.exec(block.text.trim()) : null
    const last = groups[groups.length - 1]
    if (match) {
      const pair: [string, string] = [match[1], match[2].replace(/\.$/, '')]
      if (last?.kind === 'facts') last.items.push(pair)
      else groups.push({ kind: 'facts', items: [pair] })
    } else {
      groups.push({ kind: 'block', block })
    }
  }
  return groups
}

/** A label and its value on one ruled line, set a little tighter than on the app's panels. */
function Line({ label, children, strong }: { label: string; children: string; strong?: boolean }) {
  // A long value goes under its label on a phone instead of squeezing into a narrow column.
  const long = children.length > 16
  return (
    <div
      className={cn(
        'flex justify-between gap-x-6 gap-y-0.5 border-b border-line py-2.5 last:border-b-0',
        long ? 'flex-col sm:flex-row sm:items-baseline' : 'items-baseline',
      )}
    >
      <dt className="text-[0.95rem] leading-snug text-quiet">{label}</dt>
      <dd
        className={cn(
          'num text-[0.96rem] leading-snug text-ink',
          long ? 'sm:text-right' : 'text-right',
          strong && 'font-semibold',
        )}
      >
        {children}
      </dd>
    </div>
  )
}

function BlockTitle({ children }: { children: string }) {
  return <h3 className="mb-3 text-[0.98rem] font-semibold text-ink">{children}</h3>
}

const CALLOUT = {
  warning: { icon: TriangleAlert, box: 'bg-gold-wash shadow-[inset_4px_0_0_var(--color-gold)]', mark: 'text-gold-ink' },
  danger: { icon: CircleAlert, box: 'bg-loss-wash shadow-[inset_4px_0_0_var(--color-loss)]', mark: 'text-loss' },
  info: { icon: Info, box: 'bg-brand-wash', mark: 'text-brand' },
} as const

/** A boxed remark, as in the printed plan: warnings carry an icon and the word "Attention". */
export function Callout({ level, children }: { level: keyof typeof CALLOUT; children: ReactNode }) {
  const { t } = useTranslation()
  const { icon: Icon, box, mark } = CALLOUT[level]
  return (
    <div className={cn('flex gap-3 rounded-2xl px-4 py-3.5 text-[0.95rem] leading-relaxed text-ink', box)}>
      <Icon className={cn('mt-0.5 size-[1.15rem] shrink-0', mark)} aria-hidden="true" />
      <p>
        {level !== 'info' && <b className={cn('mr-1 font-semibold', mark)}>{t('plan.attention')}.</b>}
        {children}
      </p>
    </div>
  )
}

function Facts({ items, fix }: { items: [string, string][]; fix: Fix }) {
  return (
    <dl className="border-y-[1.5px] border-ink">
      {items.map(([label, value], index) => (
        <Line key={index} label={fix(label)} strong>
          {fix(value)}
        </Line>
      ))}
    </dl>
  )
}

const TOTAL = /^(total|jami|итого|всего)\b/i

/** How a bank product fits, read from the start of its status words. */
function fitDot(status: string): string {
  if (/^(does not fit|doesn't fit|not suitable|no fit|mos kelmaydi|не подходит)/i.test(status)) return 'bg-loss'
  if (/^(may fit|might fit|may suit|could fit|mos kelishi mumkin|может подойти)/i.test(status)) return 'bg-gold'
  return 'bg-profit'
}

type TableBlock = Extract<Block, { type: 'table' }>

/** A cell is a figure when, apart from a unit word, it is made of digits. */
const figureLike = (cell: string) => (cell.match(/\p{L}/gu) ?? []).length <= 6

/** Which columns hold words. The server's list is trusted, and widened when a "number" column is clearly prose. */
function textColumns(block: TableBlock): Set<number> {
  const result = new Set(block.text_columns)
  block.columns.forEach((_, column) => {
    if (block.rows.some((row) => row[column] && !figureLike(row[column]))) result.add(column)
  })
  return result
}

/**
 * A table with several columns of words (bank offers, say) does not fit a page as a grid.
 * It is set as a ruled list instead: the name, its details, and its figures labelled beside it.
 */
function Entries({ block, text, fix }: { block: TableBlock; text: Set<number>; fix: Fix }) {
  const words = [...text].sort((a, b) => a - b)
  const [name, ...rest] = words
  const note = rest.length > 1 ? rest[rest.length - 1] : null
  const details = rest.filter((column) => column !== note)
  const figures = block.columns.map((_, i) => i).filter((i) => !text.has(i))
  return (
    <figure>
      {block.title && <BlockTitle>{fix(block.title)}</BlockTitle>}
      <ol className="border-y-[1.5px] border-y-ink">
        {block.rows.map((row, index) => (
          <li
            key={index}
            className="grid gap-x-8 gap-y-2 border-b border-line py-4 last:border-b-0 sm:grid-cols-[minmax(0,1fr)_auto]"
          >
            <div className="min-w-0">
              <p className="font-medium leading-snug text-ink">{fix(row[name] ?? '')}</p>
              {details.map((column) => (
                <p key={column} className="mt-0.5 text-[0.92rem] leading-snug text-quiet">
                  {fix(row[column] ?? '')}
                </p>
              ))}
              {note !== null && row[note] && (
                <p className="mt-2 flex gap-2 text-[0.86rem] leading-snug text-quiet">
                  <span aria-hidden="true" className={cn('mt-[0.45em] size-2 shrink-0 rounded-full', fitDot(row[note]))} />
                  {fix(row[note])}
                </p>
              )}
            </div>
            <dl className="flex gap-6 sm:block sm:space-y-1 sm:text-right">
              {figures.map((column) => (
                <div key={column}>
                  <dt className="text-[0.78rem] text-quiet">{fix(block.columns[column])}</dt>
                  <dd className="num whitespace-nowrap text-[0.95rem] text-ink">{fix(row[column] ?? '')}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ol>
    </figure>
  )
}

function Table({ block, fix }: { block: TableBlock; fix: Fix }) {
  const { t } = useTranslation()
  const text = textColumns(block)
  // The expected scenario is the one the plan stands on: its column is tinted, as in the PDF.
  const expected = block.columns.indexOf(t('scenario.expected'))
  const hl = (index: number) => index === expected && 'bg-brand-wash/70'
  if (text.size >= 3) return <Entries block={block} text={text} fix={fix} />
  const isText = (column: number) => text.has(column)
  const wide = block.columns.length >= 4
  return (
    <figure>
      {block.title && <BlockTitle>{fix(block.title)}</BlockTitle>}
      <div
        className="-mx-1 overflow-x-auto px-1 pb-1 focus-visible:outline-offset-4"
        tabIndex={wide ? 0 : undefined}
        role={wide ? 'region' : undefined}
        aria-label={wide ? `${block.title ? fix(block.title) + '. ' : ''}${t('plan.scroll')}` : undefined}
      >
        <table className={cn('w-full border-collapse text-[0.92rem]', wide && 'min-w-[38rem]')}>
          <thead>
            <tr className="border-y-[1.5px] border-y-ink">
              {block.columns.map((column, index) => (
                <th
                  key={index}
                  scope="col"
                  className={cn(
                    'px-3 py-2.5 align-bottom text-[0.82rem] font-medium leading-snug text-quiet first:pl-0 last:pr-0',
                    hl(index),
                    index === expected && 'text-brand-ink',
                    index === 0 && wide && 'sticky left-0 z-10 bg-white',
                    isText(index) ? 'text-left' : 'text-right',
                  )}
                >
                  {fix(column)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, rowIndex) => {
              const total = TOTAL.test(row[0] ?? '')
              return (
                <tr
                  key={rowIndex}
                  className={cn(
                    'border-b border-line last:border-b-[1.5px] last:border-b-ink',
                    total && 'font-semibold',
                  )}
                >
                  {row.map((cell, index) => {
                    if (isText(index)) {
                      const Cell = index === 0 ? 'th' : 'td'
                      return (
                        <Cell
                          key={index}
                          scope={index === 0 ? 'row' : undefined}
                          className={cn(
                            'px-3 py-2.5 text-left align-top leading-snug first:pl-0 last:pr-0',
                            hl(index),
                            index === 0 ? 'text-ink' : 'text-quiet',
                            index === 0 && wide && 'sticky left-0 z-10 bg-white',
                            index === 0 && !total && 'font-normal',
                          )}
                        >
                          {fix(cell)}
                        </Cell>
                      )
                    }
                    const negative = /^-\s?\d/.test(cell)
                    return (
                      <td
                        key={index}
                        className={cn(
                          'num whitespace-nowrap px-3 py-2.5 text-right align-top first:pl-0 last:pr-0',
                          negative ? 'text-loss' : 'text-ink',
                          hl(index),
                        )}
                      >
                        {negative ? '−' + fix(cell.replace(/^-\s?/, '')) : fix(cell)}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </figure>
  )
}

function OneBlock({ block, fix }: { block: Block; fix: Fix }) {
  switch (block.type) {
    case 'text':
      return <p className="text-[1.02rem] leading-[1.75] text-ink/90">{fix(block.text)}</p>
    case 'notice': {
      const level = String(block.level)
      return (
        <Callout level={level.startsWith('warn') ? 'warning' : level === 'danger' ? 'danger' : 'info'}>
          {fix(block.text)}
        </Callout>
      )
    }
    case 'kv':
      return (
        <div>
          {block.title && <BlockTitle>{fix(block.title)}</BlockTitle>}
          <dl className="border-y-[1.5px] border-ink">
            {block.items.map(([label, value], index) => (
              <Line key={index} label={fix(label)}>
                {fix(value)}
              </Line>
            ))}
          </dl>
        </div>
      )
    case 'table':
      return <Table block={block} fix={fix} />
    case 'quote':
      return (
        <figure className="border-l-[5px] border-brand pl-5">
          {block.title && <figcaption className="mb-1.5 text-sm text-quiet">{fix(block.title)}</figcaption>}
          <blockquote className="font-heading text-[1.2rem] font-medium leading-snug text-ink">
            «{fix(block.text)}»
          </blockquote>
        </figure>
      )
    case 'list':
      return (
        <div>
          {block.title && <BlockTitle>{fix(block.title)}</BlockTitle>}
          <ul className="space-y-2.5 text-[0.98rem] leading-relaxed text-ink/90">
            {block.items.map((item, index) => (
              <li key={index} className="relative pl-5">
                <span aria-hidden="true" className="absolute left-0.5 top-[0.68em] size-1.5 rounded-full bg-brand" />
                {fix(item)}
              </li>
            ))}
          </ul>
        </div>
      )
    default:
      return null
  }
}

export function Blocks({ blocks, fix }: { blocks: Block[]; fix: Fix }) {
  return (
    <div className="space-y-8">
      {group(blocks).map((item, index) =>
        item.kind === 'facts' ? (
          <Facts key={index} items={item.items} fix={fix} />
        ) : (
          <OneBlock key={index} block={item.block} fix={fix} />
        ),
      )}
    </div>
  )
}
