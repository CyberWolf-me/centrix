// The mic pill for telling Centrix by voice, on the landing card and in the intake. The hook
// behind it is use-voice-input.ts; without a voice on the server or a microphone API in the
// browser it is not `supported` and no pill is shown.

import { Loader2, Mic, Square } from 'lucide-react'
import { motion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import type { VoiceInput } from './use-voice-input'

/** The mic pill: press to talk, press again to stop. A pulsing ring and a live level bar while
 * it listens; violet while Centrix reads what was said. */
export function MicPill({ input, compact, className }: { input: VoiceInput; compact?: boolean; className?: string }) {
  // compact: the words only from sm up (the landing's narrow row keeps room for Start).
  const { t } = useTranslation()
  const { phase, level } = input
  const listening = phase === 'listening'
  const thinking = phase === 'thinking'
  return (
    <button
      type="button"
      onClick={input.toggle}
      aria-label={listening ? t('start.voice.stop') : t('start.voice.label')}
      aria-pressed={listening}
      disabled={thinking}
      className={cn(
        'group relative inline-flex h-12 shrink-0 items-center gap-2.5 rounded-full pl-1.5 text-[0.95rem] font-semibold transition-[background-color,color,box-shadow,transform] active:scale-[0.97] disabled:cursor-progress',
        listening
          ? 'bg-ink text-white shadow-card'
          : thinking
            ? 'bg-violet-wash text-violet-ink ring-1 ring-violet/30'
            : 'bg-white text-ink ring-1 ring-line hover:ring-ink/25',
        compact ? 'pr-1.5 sm:pr-4' : 'pr-4',
        className,
      )}
    >
      {listening && (
        <motion.span
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 rounded-full ring-2 ring-brand"
          initial={{ opacity: 0.7, scale: 1 }}
          animate={{ opacity: 0, scale: 1.18 }}
          transition={{ duration: 1.3, repeat: Infinity, ease: 'easeOut' }}
        />
      )}
      <span
        className={cn(
          'relative grid size-9 place-items-center rounded-full transition-colors',
          listening ? 'bg-brand text-on-brand' : thinking ? 'bg-violet text-white' : 'bg-brand-wash text-brand-ink group-hover:bg-brand group-hover:text-on-brand',
        )}
      >
        {listening ? (
          <Square className="size-3.5 fill-current" aria-hidden="true" />
        ) : thinking ? (
          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
        ) : (
          <Mic className="size-4.5" aria-hidden="true" />
        )}
      </span>
      <span className={cn(compact && 'sr-only sm:not-sr-only')}>{listening ? t('start.voice.stop') : thinking ? t('start.voice.busy') : t('start.voice.mic')}</span>
      {listening && (
        <span
          className={cn('relative h-1.5 overflow-hidden rounded-full bg-white/20', compact ? 'mr-2 w-8 sm:mr-0 sm:w-12' : 'w-12')}
          aria-hidden="true"
        >
          <span
            className="absolute inset-y-0 left-0 rounded-full bg-brand transition-[width] duration-75"
            style={{ width: `${Math.max(6, Math.round(level * 100))}%` }}
          />
        </span>
      )}
    </button>
  )
}
