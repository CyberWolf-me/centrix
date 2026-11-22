// Ask Centrix: one bar at the foot of every workspace view. A typed or spoken question gets a
// short answer built only from the workspace's own figures, shown and said aloud. When what
// was said is an entry for the ledger ("I spent 340 thousand at the bazaar"), it is handed to
// the ledger view to be confirmed there.

import { useMutation } from '@tanstack/react-query'
import { Mic, SendHorizontal, Square, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useState, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { Centrix, type CentrixMood } from '@/components/brand/centrix'
import { call, json, type Lang } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { useRecorder } from '@/lib/voice'
import { viewPath } from './nav'

export interface Answer {
  answer: string
  /** "ai": the model's words with every figure checked; "rules": the plain headline figures. */
  source: 'ai' | 'rules'
  question: string
}

/** What the voice endpoint understood: ledger entries, a question, or both. */
export interface HeardSpeech {
  transcript: string
  entries: unknown[]
  question: string
  say: string
}

export const askCentrix = (id: string, text: string, lang: Lang) => call<Answer>(`/workspaces/${id}/ask?lang=${lang}`, json('POST', { text }))

export async function hearSpeech(id: string, audio: Blob, lang: Lang): Promise<HeardSpeech> {
  const response = await fetch(`/api/workspaces/${id}/entries/voice?lang=${lang}`, {
    method: 'POST',
    body: audio,
    headers: { 'Content-Type': audio.type || 'audio/webm' },
  })
  if (!response.ok) throw new Error(String(response.status))
  return (await response.json()) as HeardSpeech
}

export function AskBar({ id, kind }: { id: string; kind: 'personal' | 'business' }) {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [shown, setShown] = useState<Answer | null>(null)
  const [failed, setFailed] = useState(false)
  // The ready-made questions show only while the box has the focus, so the bar stays small.
  const [focused, setFocused] = useState(false)
  // On a phone the bar is one round button above the tabs until it is asked for.
  const [opened, setOpened] = useState(false)
  const field = useRef<HTMLInputElement>(null)

  const ask = useMutation({
    mutationFn: async (input: string | Blob) => {
      if (typeof input === 'string') return askCentrix(id, input, lang)
      const heard = await hearSpeech(id, input, lang)
      if (heard.entries.length) return heard
      const question = heard.question || heard.transcript
      if (!question.trim()) throw new Error('nothing heard')
      return askCentrix(id, question, lang)
    },
    onMutate: () => {
      setFailed(false)
      setShown(null)
    },
    onSuccess: (out) => {
      setText('')
      if ('entries' in out) {
        // An entry, not a question: the ledger shows it for confirming.
        void navigate(viewPath(id, 'ledger'), { state: { heard: out } })
        return
      }
      // The answer is shown, not read aloud: a question asked here is answered on screen.
      setShown(out)
    },
    onError: () => setFailed(true),
  })
  const recorder = useRecorder((audio) => ask.mutate(audio))
  const recording = recorder.status !== 'idle'
  const busy = ask.isPending

  let mood: CentrixMood = 'idle'
  if (recording) mood = 'listen'
  else if (busy) mood = 'think'
  else if (shown) mood = 'happy'
  const status = recording ? t('ws.ask.listening') : busy ? t('ws.ask.thinking') : failed ? t('ws.ask.failed') : ''
  const suggestions = [1, 2, 3].map((n) => t(`ws.ask.try.${kind}.${n}`))

  const active = opened || recording || busy || shown !== null || failed
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[calc(3.75rem+env(safe-area-inset-bottom))] z-30 px-3 pb-8 sm:px-6 sm:pb-8 lg:bottom-0 lg:left-66 lg:pb-5">
      {/* A tap anywhere else puts the bar away again (phones only). */}
      {opened && !recording && !busy && (
        <button type="button" tabIndex={-1} aria-hidden="true" onClick={() => setOpened(false)} className="pointer-events-auto fixed inset-0 -z-10 cursor-default lg:hidden" />
      )}
      {!active && (
        <button
          type="button"
          onClick={() => {
            setOpened(true)
            window.setTimeout(() => field.current?.focus(), 50)
          }}
          aria-label={t('ws.ask.open')}
          title={t('ws.ask.open')}
          className="pointer-events-auto ml-auto flex h-14 items-center gap-2 rounded-full border border-line bg-white py-1 pr-4 pl-1.5 text-[0.9rem] font-semibold text-ink shadow-window lg:hidden"
        >
          <Centrix mood="idle" size={44} look="right" />
          {t('ws.ask.open')}
        </button>
      )}
      <div className={cn('pointer-events-auto mx-auto w-full max-w-[44rem]', !active && 'hidden lg:block')}>
        <AnimatePresence>
          {(shown || status) && (
            <motion.div
              key={shown ? 'answer' : 'status'}
              initial={{ opacity: 0, y: 12, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8 }}
              transition={{ duration: 0.22 }}
              className="mb-2 flex items-start gap-3 rounded-[20px] border border-line bg-white p-4 shadow-window"
              aria-live="polite"
            >
              <Centrix mood={mood} size={52} look="right" className="shrink-0" />
              <div className="min-w-0 flex-1">
                {shown ? (
                  <>
                    <p className="text-[0.78rem] text-quiet">“{shown.question}”</p>
                    <p className="mt-1 text-[0.98rem] leading-relaxed text-ink">{shown.answer}</p>
                    <p className="mt-2 text-[0.74rem] text-quiet">{t(shown.source === 'ai' ? 'ws.ask.checked' : 'ws.ask.plain')}</p>
                  </>
                ) : (
                  <p className={cn('pt-3 text-[0.95rem]', failed ? 'text-rose-ink' : 'text-quiet')}>{status}</p>
                )}
              </div>
              {shown && (
                <button
                  type="button"
                  onClick={() => setShown(null)}
                  aria-label={t('ws.ask.close')}
                  title={t('ws.ask.close')}
                  className="grid size-8 shrink-0 place-items-center rounded-full text-quiet transition-colors hover:bg-frost hover:text-ink"
                >
                  <X className="size-4" aria-hidden="true" />
                </button>
              )}
            </motion.div>
          )}
        </AnimatePresence>

        {focused && !shown && !status && !text && (
          <ul className="mb-2 flex flex-wrap justify-center gap-1.5">
            {suggestions.map((line) => (
              <li key={line}>
                <button
                  type="button"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => ask.mutate(line)}
                  className="rounded-full border border-line bg-white px-3 py-1.5 text-[0.84rem] text-ink shadow-card transition-colors hover:border-ink/40"
                >
                  {line}
                </button>
              </li>
            ))}
          </ul>
        )}

        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (text.trim() && !busy) ask.mutate(text.trim())
          }}
          className="flex items-center gap-2 rounded-full border border-line bg-white p-1.5 shadow-window"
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
                'relative grid size-11 shrink-0 place-items-center rounded-full transition-colors disabled:opacity-50',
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
            <span className="sr-only">{t('ws.ask.label')}</span>
            <input
              ref={field}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onFocus={() => setFocused(true)}
              onBlur={() => setFocused(false)}
              maxLength={500}
              placeholder={t('ws.ask.placeholder')}
              className="h-11 w-full bg-transparent px-2 text-[0.98rem] text-ink placeholder:text-quiet focus:outline-none"
            />
          </label>
          <button
            type="submit"
            disabled={!text.trim() || busy}
            aria-label={t('ws.ask.send')}
            title={t('ws.ask.send')}
            className="grid size-11 shrink-0 place-items-center rounded-full bg-brand text-on-brand transition-colors hover:bg-brand-hover disabled:opacity-40"
          >
            <SendHorizontal className="size-5" aria-hidden="true" />
          </button>
        </form>
      </div>
    </div>
  )
}
