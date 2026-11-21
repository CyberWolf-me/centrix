// The ledger by voice: say or type a cash expense, a sale or a debt; Centrix shows what it
// understood with the words it heard; nothing is saved until the owner confirms.

import { useMutation } from '@tanstack/react-query'
import { BookOpenText, Check, Mic, SendHorizontal, Square, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Centrix, CentrixSays, type CentrixMood } from '@/components/brand/centrix'
import { call, json, type Lang } from '@/lib/api'
import { MerchantLogo } from '@/components/brand/merchant'
import { money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { speak, useRecorder } from '@/lib/voice'
import { categoryName, shortDate, useRefreshWorkspace, useWorkspaceData, type WorkspaceData } from '@/lib/workspace'
import { askCentrix, type Answer } from './ask'
import { ObligationRow } from './loans'
import { Card, Empty, ViewHead } from './parts'
import { Transactions } from './spending'

type EntryKind = 'income' | 'expense' | 'lent' | 'borrowed' | 'owed_to_me' | 'i_owe'

/** One thing Centrix understood, before the owner confirms it. */
interface HeardEntry {
  kind: EntryKind
  amount: number
  /** The words the amount was read from. */
  heard: string
  counterparty: string
  what: string
  category: string
  channel: 'cash' | 'card' | 'transfer' | null
  date: string
  due: string | null
  cash_part: number | null
}

interface Heard {
  transcript: string
  entries: HeardEntry[]
  question: string
  say: string
}

async function hearVoice(id: string, audio: Blob, lang: Lang): Promise<Heard> {
  const response = await fetch(`/api/workspaces/${id}/entries/voice?lang=${lang}`, {
    method: 'POST',
    body: audio,
    headers: { 'Content-Type': audio.type || 'audio/webm' },
  })
  if (!response.ok) throw new Error(String(response.status))
  return (await response.json()) as Heard
}

const readText = (id: string, text: string, lang: Lang) => call<Heard>(`/workspaces/${id}/entries?lang=${lang}`, json('POST', { text }))
const confirm = (id: string, entries: HeardEntry[]) => call<{ saved: unknown[] }>(`/workspaces/${id}/entries/confirm`, json('POST', { entries }))

const IN: EntryKind[] = ['income', 'borrowed']

function EntryCard({ entry, workspace, onRemove }: { entry: HeardEntry; workspace: WorkspaceData; onRemove: () => void }) {
  const { t } = useTranslation()
  const lang = useLang()
  const debt = entry.kind !== 'income' && entry.kind !== 'expense'
  const details = [
    entry.counterparty,
    entry.what,
    debt ? '' : categoryName(workspace, entry.category),
    entry.cash_part ? t('ws.ledger.cash_part', { amount: money(entry.cash_part, lang) }) : entry.channel ? t(`ws.channel.${entry.channel}`) : '',
    entry.due ? t('ws.ledger.due', { date: shortDate(entry.due, lang) }) : shortDate(entry.date, lang),
  ].filter(Boolean)
  return (
    <motion.li
      layout
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.97 }}
      className="flex items-start gap-3 rounded-[16px] border border-line bg-white p-4 shadow-card"
    >
      <MerchantLogo name={entry.counterparty || entry.what} size={40} />
      <div className="min-w-0 flex-1">
        <p className="text-[0.76rem] font-semibold tracking-[0.1em] text-violet-ink uppercase">{t(`ws.entry.${entry.kind}`)}</p>
        <p className={cn('figure mt-1 text-[1.5rem] leading-none font-semibold', IN.includes(entry.kind) ? 'text-profit' : 'text-ink')}>{money(entry.amount, lang)}</p>
        <p className="mt-2 text-[0.9rem] leading-snug text-ink">{details.join(' · ')}</p>
        {entry.heard && <p className="mt-2 w-fit rounded-md bg-violet-wash px-2 py-0.5 font-mono text-[0.78rem] text-violet-ink">“{entry.heard}”</p>}
      </div>
      <button
        type="button"
        onClick={onRemove}
        aria-label={t('ws.ledger.remove')}
        title={t('ws.ledger.remove')}
        className="grid size-8 shrink-0 place-items-center rounded-full text-quiet transition-colors hover:bg-frost hover:text-ink"
      >
        <X className="size-4" aria-hidden="true" />
      </button>
    </motion.li>
  )
}

export default function Ledger() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const refresh = useRefreshWorkspace(id)
  const [text, setText] = useState('')
  // The Ask bar hands over what it heard when that was an entry, not a question.
  const handed = (useLocation().state as { heard?: Heard } | null)?.heard ?? null
  const [heard, setHeard] = useState<Heard | null>(handed)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [note, setNote] = useState<'saved' | 'nothing' | 'failed' | null>(null)

  const take = (out: Heard) => {
    setHeard(out.entries.length || out.question ? out : null)
    setNote(out.entries.length || out.question ? null : 'nothing')
    setAnswer(null)
    if (out.say && out.entries.length) speak(out.say, lang, 'happy')
    if (out.question)
      void askCentrix(id, out.question, lang)
        .then((reply) => {
          setAnswer(reply)
          if (!out.entries.length) speak(reply.answer, lang, 'happy')
        })
        .catch(() => setAnswer(null))
  }
  const read = useMutation({
    mutationFn: (input: string | Blob) => (typeof input === 'string' ? readText(id, input, lang) : hearVoice(id, input, lang)),
    onMutate: () => setNote(null),
    onSuccess: (out) => {
      setText('')
      take(out)
    },
    onError: () => setNote('failed'),
  })
  const save = useMutation({
    mutationFn: (entries: HeardEntry[]) => confirm(id, entries),
    onSuccess: () => {
      setHeard(null)
      setNote('saved')
      speak(t('ws.ledger.saved'), lang, 'happy')
      refresh()
    },
    onError: () => setNote('failed'),
  })
  const recorder = useRecorder((audio) => read.mutate(audio))
  const recording = recorder.status !== 'idle'
  const busy = read.isPending || save.isPending

  let mood: CentrixMood = 'idle'
  let line = heard?.say ?? ''
  if (recording) {
    mood = 'listen'
    line = t('ws.ledger.listening')
  } else if (read.isPending) {
    mood = 'think'
    line = t('ws.ledger.reading')
  } else if (note === 'saved') {
    mood = 'celebrate'
    line = t('ws.ledger.saved')
  } else if (note === 'nothing') line = t('ws.ledger.nothing')
  else if (note === 'failed') line = t('ws.ledger.failed')
  else if (recorder.problem === 'denied' || recorder.problem === 'nomic') line = t('ws.ledger.mic.denied')
  else if (recorder.problem === 'short') line = t('ws.ledger.mic.short')
  else if (heard) mood = 'write'

  const remove = (index: number) => setHeard((now) => (now ? { ...now, entries: now.entries.filter((_, at) => at !== index) } : now))
  const open = workspace.obligations.filter((item) => item.status !== 'closed')

  return (
    <>
      <ViewHead icon={<BookOpenText strokeWidth={1.75} />} kicker={t('ws.view.ledger')} title={t('ws.ledger.title')} lead={t('ws.ledger.lead')} />

      <div className="grid grid-cols-1 gap-4 @4xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          <section className="rounded-[22px] border border-line bg-white p-2 shadow-window">
            <div className="flex items-end gap-3 px-3 pt-3 sm:px-4">
              <Centrix mood={mood} size={76} look="right" className="-mb-1 shrink-0" />
              <div className="mb-4 min-h-[3.2rem] min-w-0 flex-1" aria-live="polite">
                {line && (
                  <CentrixSays tail="left" className="w-fit max-w-full text-[0.95rem]">
                    {line}
                  </CentrixSays>
                )}
              </div>
            </div>
            <form
              onSubmit={(event) => {
                event.preventDefault()
                if (text.trim() && !busy) read.mutate(text.trim())
              }}
              className="flex items-center gap-2 rounded-[16px] bg-cloud p-2"
            >
              {recorder.supported && (
                <button
                  type="button"
                  onClick={() => (recording ? recorder.stop() : recorder.start())}
                  disabled={busy}
                  aria-pressed={recording}
                  aria-label={t(recording ? 'ws.ledger.mic.stop' : 'ws.ledger.mic')}
                  title={t(recording ? 'ws.ledger.mic.stop' : 'ws.ledger.mic')}
                  className={cn(
                    'relative grid size-12 shrink-0 place-items-center rounded-full transition-colors disabled:opacity-50',
                    recording ? 'bg-violet text-white' : 'bg-ink text-brand hover:bg-ink-soft',
                  )}
                >
                  {recording && (
                    <span
                      aria-hidden="true"
                      className="absolute inset-0 rounded-full bg-violet/35"
                      style={{ transform: `scale(${1 + Math.min(1, recorder.level * 4) * 0.5})`, transition: 'transform 80ms linear' }}
                    />
                  )}
                  {recording ? <Square className="relative size-4 fill-current" aria-hidden="true" /> : <Mic className="relative size-5" aria-hidden="true" />}
                </button>
              )}
              <label className="min-w-0 flex-1">
                <span className="sr-only">{t('ws.ledger.title')}</span>
                <input
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  maxLength={1200}
                  placeholder={t(`ws.ledger.placeholder.${workspace.kind === 'business' ? 'business' : 'personal'}`)}
                  className="h-12 w-full rounded-full border border-line bg-white px-4 text-[0.98rem] text-ink placeholder:text-quiet focus:border-ink/40 focus:outline-none"
                />
              </label>
              <button
                type="submit"
                disabled={!text.trim() || busy}
                aria-label={t('ws.ledger.send')}
                title={t('ws.ledger.send')}
                className="grid size-12 shrink-0 place-items-center rounded-full bg-brand text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-40"
              >
                <SendHorizontal className="size-5" aria-hidden="true" />
              </button>
            </form>
          </section>

          {heard && (
            <section aria-label={t('ws.ledger.heard')}>
              <p className="px-1 text-[0.84rem] text-quiet">
                <span className="font-semibold text-ink">{t('ws.ledger.heard')}:</span> “{heard.transcript}”
              </p>
              <ul className="mt-2 space-y-2">
                <AnimatePresence initial={false}>
                  {heard.entries.map((entry, index) => (
                    <EntryCard key={`${entry.kind}-${entry.amount}-${entry.heard}-${index}`} entry={entry} workspace={workspace} onRemove={() => remove(index)} />
                  ))}
                </AnimatePresence>
              </ul>
              {heard.question && (
                <p className="mt-2 rounded-[14px] bg-violet-wash px-4 py-3 text-[0.92rem] text-ink">
                  <span className="font-semibold text-violet-ink">{t('ws.ledger.question')}:</span> {heard.question}
                  {answer && (
                    <span className="mt-2 block border-t border-violet/15 pt-2 leading-relaxed">
                      <span className="font-semibold text-violet-ink">{t('ws.ledger.answer')}:</span> {answer.answer}
                    </span>
                  )}
                </p>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                {heard.entries.length > 0 && (
                  <button
                    type="button"
                    onClick={() => save.mutate(heard.entries)}
                    disabled={busy}
                    className="inline-flex items-center gap-2 rounded-full bg-brand px-5 py-2.5 text-[0.96rem] font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover disabled:opacity-60"
                  >
                    <Check className="size-4" aria-hidden="true" />
                    {t('ws.ledger.confirm')}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setHeard(null)}
                  className="rounded-full border border-line bg-white px-5 py-2.5 text-[0.96rem] font-medium text-ink hover:border-ink/40"
                >
                  {t('ws.ledger.discard')}
                </button>
              </div>
            </section>
          )}
        </div>

        <Card title={t('ws.ledger.debts')} className="self-start">
          {open.length ? (
            <ul className="divide-y divide-line/70">
              {open.map((item) => (
                <ObligationRow key={item.id} item={item} />
              ))}
            </ul>
          ) : (
            <Empty>{t('ws.loan.obligations.none')}</Empty>
          )}
        </Card>
      </div>

      <div className="mt-4">
        <Transactions workspace={workspace} title={t('ws.ledger.recent')} />
      </div>
    </>
  )
}
