import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowUp,
  BookOpen,
  Building2,
  CalendarClock,
  Calculator,
  Info,
  Landmark,
  PenLine,
  RefreshCw,
  Search,
  TriangleAlert,
  Volume2,
  X,
} from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { Fragment, useEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Centrix, type CentrixMood } from '@/components/brand/centrix'
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'
import { api, ApiError, chatApi, type ChatMessage } from '@/lib/api'
import { useBusinessEvents } from '@/lib/events'
import { useLang } from '@/lib/i18n'
import { spokenText, textLang, useVoice } from '@/lib/voice'
import { tidy } from '@/lib/format'
import { cn } from '@/lib/utils'

type Kind = 'search' | 'read' | 'calc' | 'write' | 'note'
interface Line {
  id: number
  kind: Kind
  text: string
}

const KIND_ICON = { search: Search, read: BookOpen, calc: Calculator, write: PenLine, note: Info } as const

/** The server sends the numbers it could not trace as a list; older answers say only yes or no. */
function flagged(message: ChatMessage): string[] {
  const raw = message.unverified as unknown
  if (Array.isArray(raw)) return raw.filter((item): item is string => typeof item === 'string' && item.length > 0)
  return raw ? [''] : []
}

/** Marks every unverified number in a piece of text. */
function marked(text: string, numbers: string[], label: string): ReactNode {
  const wanted = numbers.filter(Boolean)
  if (!wanted.length) return text
  const escaped = wanted.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).sort((a, b) => b.length - a.length)
  return text.split(new RegExp(`(${escaped.join('|')})`)).map((part, index) =>
    wanted.includes(part) ? (
      <mark key={index} className="rounded bg-gold-wash px-0.5 text-ink underline decoration-gold decoration-wavy decoration-2 underline-offset-4">
        {part}
        <span className="sr-only"> ({label})</span>
      </mark>
    ) : (
      <Fragment key={index}>{part}</Fragment>
    ),
  )
}

/** **bold** inside a line, with unverified numbers marked. */
function inline(text: string, numbers: string[], label: string): ReactNode {
  return text.split(/(\*\*[^*]+\*\*)/).map((part, index) =>
    part.startsWith('**') && part.endsWith('**') ? (
      <strong key={index} className="font-semibold">
        {marked(part.slice(2, -2), numbers, label)}
      </strong>
    ) : (
      <Fragment key={index}>{marked(part, numbers, label)}</Fragment>
    ),
  )
}

/** The small slice of markdown the adviser writes: paragraphs, "- " bullets and **bold**. */
function Reply({ text, numbers, label }: { text: string; numbers: string[]; label: string }) {
  const blocks = text.replace(/\r\n/g, '\n').split(/\n\s*\n/)
  return (
    <div className="space-y-2.5">
      {blocks.map((block, index) => {
        const lines = block.split('\n').filter((line) => line.trim())
        const bullets = lines.length > 0 && lines.every((line) => /^\s*[-*•]\s+/.test(line))
        if (bullets) {
          return (
            <ul key={index} className="space-y-1.5">
              {lines.map((line, at) => (
                <li key={at} className="flex gap-2">
                  <span className="mt-[0.6em] size-1.5 shrink-0 rounded-full bg-brand" aria-hidden="true" />
                  <span>{inline(line.replace(/^\s*[-*•]\s+/, ''), numbers, label)}</span>
                </li>
              ))}
            </ul>
          )
        }
        return (
          <p key={index} className="whitespace-pre-line">
            {inline(lines.join('\n'), numbers, label)}
          </p>
        )
      })}
    </div>
  )
}

// Which answers changed the figures; kept for the visit, so a reload still shows the chip.
const changedKey = (id: string) => `centrix.chat.changed.${id}`
function readChanged(id: string): number[] {
  try {
    const raw = JSON.parse(sessionStorage.getItem(changedKey(id)) ?? '[]')
    return Array.isArray(raw) ? raw.filter((item): item is number => typeof item === 'number') : []
  } catch {
    return []
  }
}
function saveChanged(id: string, ids: number[]): void {
  try {
    sessionStorage.setItem(changedKey(id), JSON.stringify(ids.slice(-50)))
  } catch {
    // Storage refused: the chip simply lasts until the page reloads.
  }
}

/** "7 846 571" never breaks between its groups of digits. */
function keepTogether(text: string): string {
  return text.replace(/(\d) (?=\d{3}(?!\d))/g, (_, digit: string) => digit + String.fromCharCode(160))
}

function Avatar({ mood = 'idle', hidden = false }: { mood?: CentrixMood; hidden?: boolean }) {
  return (
    <span className={cn('mt-0.5 grid size-9 shrink-0 place-items-center', hidden && 'invisible')} aria-hidden="true">
      <Centrix mood={mood} size={32} look="right" />
    </span>
  )
}

// The answer being read aloud (one at a time across the chat).
let listening: number | null = null

/** Reads a Centrix answer aloud: the text without markdown, the first sentences of a long one. */
function Listen({ id, text }: { id: number; text: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const voice = useVoice()
  if (!voice.available) return null
  const active = voice.speaking && listening === id
  return (
    <button
      type="button"
      onClick={() => {
        voice.stop()
        if (active) return
        listening = id
        if (!voice.on) voice.toggle()
        voice.speak(spokenText(text), textLang(text, lang), 'listen')
      }}
      aria-label={t(active ? 'chat.listen.stop' : 'chat.listen')}
      title={t(active ? 'chat.listen.stop' : 'chat.listen')}
      className={cn(
        'mt-1.5 grid size-7 place-items-center rounded-full hover:bg-cloud hover:text-ink',
        active ? 'text-violet' : 'text-quiet',
      )}
    >
      <Volume2 className={cn('size-3.5', active && 'animate-pulse')} aria-hidden="true" />
    </button>
  )
}

function Bubble({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('rounded-[1.25rem] rounded-tl-md bg-white px-4 py-3 text-[0.95rem] leading-relaxed text-ink shadow-card', className)}>
      {children}
    </div>
  )
}

/** Centrix in a side panel. Its what-if answers rerun the calculators and change every figure in the report. */
export function ChatSheet({
  businessId,
  open,
  onOpenChange,
  initial = null,
  onInitialUsed,
}: {
  businessId: string
  open: boolean
  onOpenChange: (open: boolean) => void
  /** A question typed in the Ask Centrix bar: sent as soon as the chat is ready. */
  initial?: string | null
  onInitialUsed?: () => void
}) {
  const input = useRef<HTMLTextAreaElement>(null)
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        showCloseButton={false}
        className="flex w-full flex-col gap-0 border-l-0 bg-frost p-0 data-[side=right]:w-full sm:max-w-[30rem] data-[side=right]:sm:max-w-[30rem]"
        initialFocus={input}
      >
        <Conversation
          frame="sheet"
          businessId={businessId}
          active={open}
          inputRef={input}
          initial={initial}
          onInitialUsed={onInitialUsed}
          onLeave={() => onOpenChange(false)}
        />
      </SheetContent>
    </Sheet>
  )
}

/** Centrix as a view of the report: the same conversation, filling the content area. */
export function ChatPanel({
  businessId,
  initial = null,
  onInitialUsed,
  className,
}: {
  businessId: string
  initial?: string | null
  onInitialUsed?: () => void
  className?: string
}) {
  const input = useRef<HTMLTextAreaElement>(null)
  return (
    <div className={cn('flex flex-col overflow-hidden rounded-[22px] border border-line bg-cloud shadow-window', className)}>
      <Conversation
        frame="page"
        businessId={businessId}
        active
        inputRef={input}
        initial={initial}
        onInitialUsed={onInitialUsed}
      />
    </div>
  )
}

function Conversation({
  frame,
  businessId,
  active,
  inputRef: input,
  initial = null,
  onInitialUsed,
  onLeave,
}: {
  frame: 'sheet' | 'page'
  businessId: string
  /** The conversation is on screen: load it. */
  active: boolean
  inputRef: RefObject<HTMLTextAreaElement | null>
  initial?: string | null
  onInitialUsed?: () => void
  /** Called when a link inside leads to another view. */
  onLeave?: () => void
}) {
  const page = frame === 'page'
  const { t } = useTranslation()
  const lang = useLang()
  const client = useQueryClient()
  const [text, setText] = useState('')
  const [sending, setSending] = useState<string | null>(null)
  const [runId, setRunId] = useState<number | null>(null)
  const [lines, setLines] = useState<Line[]>([])
  const [changed, setChanged] = useState<number[]>(() => readChanged(businessId))
  const [runFailed, setRunFailed] = useState(false)
  const [cheer, setCheer] = useState(false)
  const pendingChange = useRef(false)
  const end = useRef<HTMLDivElement>(null)

  const chat = useQuery({
    queryKey: ['chat', businessId],
    queryFn: () => api.chat(businessId),
    enabled: active,
  })
  const latest = useQuery({
    queryKey: ['chat-run', businessId],
    queryFn: () => chatApi.latestRun(businessId),
    enabled: active,
  })

  // Centrix's live work for the current answer.
  useBusinessEvents(businessId, (event) => {
    if (event.type === 'run.started' && event.data.kind === 'chat') {
      setRunId(event.data.run_id)
      setLines([])
      setRunFailed(false)
    } else if (event.type === 'run.activity' && event.data.run_id === runId) {
      setLines((current) => [...current.slice(-5), { id: event.id, kind: event.data.kind, text: event.data.text }])
    } else if (event.type === 'results.updated' && event.data.source === 'advisor') {
      pendingChange.current = true
    } else if (event.type === 'chat.message' && event.data.role === 'assistant') {
      if (pendingChange.current) {
        const next = [...changed, event.data.id]
        setChanged(next)
        saveChanged(businessId, next)
      }
      pendingChange.current = false
      setCheer(true)
    } else if (event.type === 'run.finished' && event.data.kind === 'chat') {
      setRunId(null)
      setLines([])
      if (event.data.status !== 'done') setRunFailed(true)
      void client.invalidateQueries({ queryKey: ['chat-run', businessId] })
    }
  })

  useEffect(() => {
    if (!cheer) return
    const timer = setTimeout(() => setCheer(false), 2200)
    return () => clearTimeout(timer)
  }, [cheer])

  const send = useMutation({
    mutationFn: (message: string) => api.sendChat(businessId, message, lang),
    onMutate: (message) => {
      setSending(message)
      setRunFailed(false)
    },
    onSuccess: (run) => {
      setText('')
      setRunId((current) => current ?? run.id)
      void client.invalidateQueries({ queryKey: ['chat', businessId] })
    },
    onSettled: () => setSending(null),
  })

  const messages = chat.data?.messages ?? []
  const available = chat.data?.available ?? true
  const ready = !!chat.data
  const stillRunning = latest.data?.run?.status === 'running'
  const waiting = send.isPending || runId !== null || (stillRunning && messages.at(-1)?.role === 'user')
  const counting = lines.some((line) => line.kind === 'calc')
  const mood: CentrixMood = !available ? 'sleep' : waiting ? (counting ? 'count' : 'think') : cheer ? 'happy' : 'idle'

  // Follow the conversation; a new answer is shown from its first line, not its last.
  const list = useRef<HTMLOListElement>(null)
  const lastRole = messages.at(-1)?.role
  useEffect(() => {
    const answers = list.current?.querySelectorAll('li[data-answer]')
    const last = answers?.[answers.length - 1]
    if (lastRole === 'assistant' && !waiting && last) last.scrollIntoView({ block: 'start', behavior: 'smooth' })
    else end.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
  }, [messages.length, lastRole, waiting, lines.length, sending])

  const submit = (message: string) => {
    const trimmed = message.trim()
    if (trimmed && available && !waiting) send.mutate(trimmed)
  }

  // The bar's question goes out once, when the chat has loaded and can answer.
  useEffect(() => {
    if (!active || !initial || !ready) return
    onInitialUsed?.()
    if (available && !waiting) send.mutate(initial.trim())
    else setText(initial)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, initial, ready])

  const busyError = send.error instanceof ApiError && send.error.status === 409
  const shown: ChatMessage[] =
    sending && !messages.some((m) => m.role === 'user' && m.text === sending && m === messages.at(-1))
      ? [...messages, { id: -1, role: 'user', text: sending, unverified: [] }]
      : messages
  const suggestions = [
    ['chat.q1', Building2],
    ['chat.q2', Landmark],
    ['chat.q3', CalendarClock],
  ] as const

  const status = !available ? t('chat.unavailable.title') : waiting ? (counting ? t('chat.counting') : t('chat.thinking')) : t('chat.subtitle')
  // On the page the conversation keeps a readable width inside the wide content area.
  const measure = page ? 'mx-auto w-full max-w-[46rem]' : ''

  return (
    <>
        <header className={cn('flex items-center gap-3 border-b border-line bg-white px-4 py-3', page ? 'sm:px-6' : 'sm:px-5')}>
          <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-brand-wash">
            <Centrix mood={mood} size={44} look="down" />
          </span>
          <div className="min-w-0 flex-1">
            {page ? (
              <>
                <h2 className="font-heading text-[1.2rem] font-semibold text-ink">{t('chat.title')}</h2>
                <p className="text-[0.85rem] text-quiet" aria-live="polite">{status}</p>
              </>
            ) : (
              <>
                <SheetTitle className="font-heading text-[1.2rem] font-semibold text-ink">{t('chat.title')}</SheetTitle>
                <SheetDescription className="text-[0.85rem] text-quiet">{status}</SheetDescription>
              </>
            )}
          </div>
          {page ? (
            <p className="hidden max-w-[22rem] text-right text-[0.82rem] leading-snug text-quiet md:block">{t('app.advisor.note')}</p>
          ) : (
            <SheetClose
              aria-label={t('chat.close')}
              className="grid size-10 place-items-center rounded-full text-ink transition-colors hover:bg-frost"
            >
              <X className="size-5" aria-hidden="true" />
            </SheetClose>
          )}
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-5" aria-live="polite" aria-busy={waiting}>
          <div className={measure}>
          {ready && !available ? (
            <div className="flex flex-col items-center px-2 pt-6 text-center">
              <Centrix mood="sleep" size={120} />
              <p className="mt-4 font-heading text-[1.15rem] font-semibold text-ink">{t('chat.unavailable.title')}</p>
              <p className="mt-2 max-w-[34ch] text-[0.92rem] leading-relaxed text-quiet">{t('chat.unavailable')}</p>
              <Link
                to={`/b/${businessId}/money`}
                onClick={() => onLeave?.()}
                className="mt-5 inline-flex h-11 items-center rounded-full bg-ink px-5 text-[0.92rem] font-semibold text-white transition-colors hover:bg-ink-soft"
              >
                {t('chat.unavailable.action')}
              </Link>
            </div>
          ) : (
            <ol ref={list} className="space-y-4">
              <li className="flex gap-2.5">
                <Avatar />
                <Bubble>
                  <p>{t('chat.hello')}</p>
                  <p className="mt-2 text-[0.85rem] text-quiet">{t('chat.lead')}</p>
                </Bubble>
              </li>

              {shown.length === 0 && (
                <li className="pl-[2.875rem]">
                  <p className="text-[0.82rem] text-quiet">{t('chat.try')}</p>
                  <ul className="mt-2 space-y-2">
                    {suggestions.map(([key, Icon]) => (
                      <li key={key}>
                        <button
                          type="button"
                          disabled={!available || waiting}
                          onClick={() => submit(t(key))}
                          className="flex w-full items-center gap-3 rounded-2xl border border-line bg-white px-3.5 py-3 text-left text-[0.92rem] font-medium text-ink transition-colors hover:border-brand hover:bg-brand-wash disabled:pointer-events-none disabled:opacity-55"
                        >
                          <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-frost text-brand-ink">
                            <Icon className="size-4" aria-hidden="true" />
                          </span>
                          {t(key)}
                        </button>
                      </li>
                    ))}
                  </ul>
                </li>
              )}

              {shown.map((message, index) => {
                if (message.role === 'user') {
                  return (
                    <li key={message.id} className="flex justify-end pl-10">
                      <p className="sr-only">{t('chat.you')}:</p>
                      <p className="whitespace-pre-wrap rounded-[1.25rem] rounded-tr-md bg-ink px-4 py-3 text-[0.95rem] leading-relaxed text-white">
                        {message.text}
                      </p>
                    </li>
                  )
                }
                const numbers = flagged(message)
                const grouped = shown[index - 1]?.role === 'assistant'
                return (
                  <li key={message.id} data-answer="" className="flex scroll-mt-4 gap-2.5 pr-4">
                    <Avatar hidden={grouped} />
                    <div className="min-w-0 flex-1">
                      <p className="sr-only">{t('chat.title')}:</p>
                      <Bubble>
                        <Reply text={keepTogether(tidy(message.text))} numbers={numbers} label={t('chat.unverifiedNumber')} />
                        {numbers.length > 0 && (
                          <p className="mt-3 flex gap-1.5 border-t border-line pt-2.5 text-[0.82rem] text-gold-ink">
                            <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                            {t('chat.unverified')}
                          </p>
                        )}
                      </Bubble>
                      <Listen id={message.id} text={tidy(message.text)} />
                      {changed.includes(message.id) && (
                        <div className="mt-2 inline-flex flex-wrap items-center gap-x-2 gap-y-1 rounded-2xl bg-profit-wash px-3 py-2 text-[0.82rem] font-semibold text-ink">
                          <RefreshCw className="size-3.5 text-profit" aria-hidden="true" />
                          {t('chat.changed')}
                          <Link
                            to={`/b/${businessId}/money`}
                            onClick={() => onLeave?.()}
                            className="rounded font-medium text-brand-ink underline decoration-brand/40 underline-offset-2 hover:decoration-brand"
                          >
                            {t('chat.changed.open')}
                          </Link>
                        </div>
                      )}
                    </div>
                  </li>
                )
              })}

              {waiting && (
                <li className="flex gap-2.5 pr-4" role="status">
                  <span className="grid size-9 shrink-0 place-items-center" aria-hidden="true">
                    <Centrix mood={counting ? 'count' : 'think'} size={32} look="up" />
                  </span>
                  <Bubble className="min-w-0 flex-1">
                    <p className="font-medium">
                      <span className="animate-writing">{counting ? t('chat.counting') : t('chat.thinking')}</span>
                    </p>
                    <p className="mt-0.5 text-[0.82rem] text-quiet">{t('chat.patience')}</p>
                    {lines.length > 0 && (
                      <ul aria-label={t('chat.activity')} className="mt-3 space-y-1.5 border-t border-line pt-3">
                        <AnimatePresence initial={false}>
                          {lines.map((line) => {
                            const Icon = KIND_ICON[line.kind] ?? Info
                            return (
                              <motion.li
                                key={line.id}
                                initial={{ opacity: 0, y: 6 }}
                                animate={{ opacity: 1, y: 0 }}
                                className="flex gap-2 text-[0.82rem] leading-snug text-ink/80"
                              >
                                <Icon className="mt-0.5 size-3.5 shrink-0 text-brand" aria-hidden="true" />
                                <span className="min-w-0 break-words">{line.text}</span>
                              </motion.li>
                            )
                          })}
                        </AnimatePresence>
                      </ul>
                    )}
                  </Bubble>
                </li>
              )}

              {runFailed && !waiting && (
                <li className="flex gap-2.5 pr-4">
                  <Avatar mood="think" />
                  <Bubble className="text-quiet">{t('chat.runFailed')}</Bubble>
                </li>
              )}
            </ol>
          )}
          {send.isError && (
            <p role="alert" className="mt-4 text-center text-sm text-loss">
              {busyError ? t('chat.busy') : t('chat.failed')}
            </p>
          )}
          <div ref={end} />
          </div>
        </div>

        {available && (
        <form
          onSubmit={(event) => {
            event.preventDefault()
            submit(text)
          }}
          className="border-t border-line bg-white p-3 sm:p-4"
        >
          <div className={cn('flex items-end gap-2 rounded-[1.5rem] border-2 border-line bg-white p-1.5 pl-4 transition-colors focus-within:border-brand', measure)}>
            <textarea
              ref={input}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  submit(text)
                }
              }}
              rows={1}
              maxLength={2000}
              disabled={!available}
              aria-label={t('chat.placeholder')}
              placeholder={t('chat.placeholder')}
              className="max-h-36 min-h-11 flex-1 resize-none bg-transparent py-2.5 text-[0.95rem] text-ink outline-none [field-sizing:content] placeholder:text-quiet disabled:cursor-not-allowed"
            />
            <button
              type="submit"
              disabled={!available || waiting || text.trim() === ''}
              aria-label={t('chat.send')}
              className="grid size-11 shrink-0 place-items-center rounded-full bg-brand text-on-brand shadow-cta transition-[background-color,opacity] hover:bg-brand-hover disabled:opacity-35 disabled:shadow-none"
            >
              <ArrowUp className="size-5" aria-hidden="true" />
            </button>
          </div>
        </form>
        )}
    </>
  )
}
