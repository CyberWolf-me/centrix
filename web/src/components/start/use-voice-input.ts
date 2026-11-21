// Telling Centrix by voice: records the owner, sends the audio to be heard and read
// (POST /api/voice/intake) and hands back the filled-in fields. The mic pill is voice-input.tsx.

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { CentrixMood } from '@/components/brand/centrix'
import { voiceIntake, type VoiceFill } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { speak, useRecorder } from '@/lib/voice'

export type VoicePhase = 'idle' | 'listening' | 'thinking'

export interface VoiceInput {
  supported: boolean
  phase: VoicePhase
  level: number
  toggle: () => void
  /** What Centrix says about the recording now, and how it looks; null when there is nothing. */
  line: string | null
  mood: CentrixMood | null
}

/** Records, hears and reads. `onFill` gets a result with at least one field. */
export function useVoiceInput(onFill: (fill: VoiceFill) => void): VoiceInput {
  const { t } = useTranslation()
  const lang = useLang()
  const [thinking, setThinking] = useState(false)
  // Centrix's answer when nothing usable was heard, or when hearing failed.
  const [missed, setMissed] = useState<string | null>(null)
  const recorder = useRecorder((audio) => {
    setThinking(true)
    voiceIntake(audio, lang)
      .then((fill) => {
        if (Object.keys(fill.fields).length) {
          setMissed(null)
          onFill(fill)
        } else {
          setMissed(fill.say)
          speak(fill.say, lang, 'think')
        }
      })
      .catch(() => setMissed(t('start.voice.failed')))
      .finally(() => setThinking(false))
  })

  const phase: VoicePhase = thinking ? 'thinking' : recorder.status === 'idle' ? 'idle' : 'listening'
  let line: string | null = null
  let mood: CentrixMood | null = null
  if (phase === 'listening') {
    line = t('start.voice.listening')
    mood = 'listen'
  } else if (phase === 'thinking') {
    line = t('start.voice.thinking')
    mood = 'think'
  } else if (recorder.problem) {
    line = t(`start.voice.${recorder.problem}`)
    mood = 'think'
  } else if (missed) {
    line = missed
    mood = 'think'
  }

  return {
    supported: recorder.supported,
    phase,
    level: recorder.level,
    line,
    mood,
    toggle: () => {
      if (phase === 'thinking') return
      setMissed(null)
      if (phase === 'listening') recorder.stop()
      else recorder.start()
    },
  }
}
