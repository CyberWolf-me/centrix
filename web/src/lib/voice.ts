// Centrix's voice. The server turns a line into speech in the tone of Centrix's mood (VoiceLab,
// cached, the key never leaves the server); this file plays it. One line plays at a time and at
// most one waits: a newer line replaces the waiting one, so the voice never lags far behind the
// screen. An AnalyserNode gives a 0..1 level for Centrix's LED mouth. Without a voice on the
// server (no key), all of this does nothing and no toggle is shown. Speech to text (the intake's
// voice input) can sit beside this, with its own section.

import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { CentrixMood } from '@/components/brand/centrix'
import type { Lang } from './api'

/** The longest line the server speaks (app/api/voice.py). */
export const MAX_SPOKEN = 400
const STORAGE_KEY = 'centrix.voice'
const KEEP_BUFFERS = 60

interface Line {
  text: string
  lang: Lang
  /** Centrix's mood: the server turns it into a tone (a speech tag and a speed). */
  mood: CentrixMood
}

interface State {
  available: boolean
  on: boolean
  speaking: boolean
}

// ---------------------------------------------------------------- state

function readOn(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== 'off'
  } catch {
    return true
  }
}

let state: State = { available: false, on: readOn(), speaking: false }
const listeners = new Set<() => void>()

function set(next: Partial<State>) {
  const merged = { ...state, ...next }
  if (merged.available === state.available && merged.on === state.on && merged.speaking === state.speaking) return
  state = merged
  for (const listener of listeners) listener()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

let meta: Promise<void> | null = null

/** Asks the server once whether Centrix can speak. */
function loadMeta(): Promise<void> {
  meta ??= fetch('/api/meta/voice')
    .then((response) => (response.ok ? response.json() : { available: false }))
    .then((body: { available?: boolean }) => set({ available: Boolean(body.available) }))
    .catch(() => set({ available: false }))
  return meta
}

// ---------------------------------------------------------------- audio

let context: AudioContext | null = null
let analyser: AnalyserNode | null = null

function audio(): AudioContext | null {
  if (context) return context
  const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!Ctor) return null
  context = new Ctor()
  analyser = context.createAnalyser()
  analyser.fftSize = 512
  analyser.smoothingTimeConstant = 0.6
  analyser.connect(context.destination)
  return context
}

/** Browsers start audio only after a click or a key press: resume on the first one. */
function unlock() {
  const ctx = audio()
  if (ctx && ctx.state === 'suspended') {
    void ctx.resume().then(() => {
      // A line that arrived while audio was locked plays now.
      if (!current && pending) next()
    })
  }
}
if (typeof window !== 'undefined') {
  for (const name of ['pointerdown', 'keydown', 'touchend'] as const) {
    window.addEventListener(name, unlock, { capture: true, passive: true })
  }
}

const buffers = new Map<string, Promise<AudioBuffer>>()

function load(line: Line): Promise<AudioBuffer> {
  const key = `${line.lang}|${line.mood}|${line.text}`
  let found = buffers.get(key)
  if (!found) {
    found = fetch('/api/voice', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(line),
    })
      .then((response) => {
        if (!response.ok) throw new Error(`voice ${response.status}`)
        return response.arrayBuffer()
      })
      .then((data) => {
        const ctx = audio()
        if (!ctx) throw new Error('no audio')
        return ctx.decodeAudioData(data)
      })
    found.catch(() => buffers.delete(key))
    buffers.set(key, found)
    while (buffers.size > KEEP_BUFFERS) buffers.delete(buffers.keys().next().value as string)
  }
  return found
}

let current: { line: Line; source: AudioBufferSourceNode | null; token: number } | null = null
let pending: Line | null = null
let token = 0

function next() {
  const line = pending
  pending = null
  if (!line) {
    current = null
    set({ speaking: false })
    return
  }
  const mine = ++token
  current = { line, source: null, token: mine }
  set({ speaking: true })
  load(line)
    .then((buffer) => {
      if (!current || current.token !== mine) return
      const ctx = audio()
      if (!ctx || !analyser || ctx.state !== 'running') throw new Error('audio locked')
      const source = ctx.createBufferSource()
      source.buffer = buffer
      source.connect(analyser)
      source.onended = () => {
        if (current?.token === mine) next()
      }
      current.source = source
      source.start()
      meter()
    })
    .catch(() => {
      if (current?.token === mine) next()
    })
}

const CYRILLIC = /[\u0400-\u04FF]/
const ADDRESS = /[a-z0-9-]+\.[a-z]{2,}/i

/** Text in another alphabet than `lang` is written in: Cyrillic words in an Uzbek or English
 * line (a Russian search query, a page title, a product's name). */
export function otherScript(text: string, lang: Lang): boolean {
  return lang !== 'ru' && CYRILLIC.test(text)
}

/** Whether a line reads well aloud in `lang`: all of it in that language's alphabet, and no
 * web address in it (a voice spells those out). Screens use it to pick a plainer line. */
export function speakable(text: string, lang: Lang): boolean {
  return !otherScript(text, lang) && !ADDRESS.test(text)
}

/** Says `text` in the tone of `mood`, now or right after the line that is playing (replacing
 * any line waiting). A line with words in another alphabet is not said at all: each language
 * has its own voice, and it would read them as gibberish. */
export function speak(text: string, lang: Lang, mood: CentrixMood = 'listen') {
  const clean = text.replace(/\s+/g, ' ').trim()
  if (!state.available || !state.on || !clean || clean.length > MAX_SPOKEN || otherScript(clean, lang)) return
  const line = { text: clean, lang, mood }
  if (current && current.line.text === clean && current.line.lang === lang) return
  pending = line
  const ctx = audio()
  if (ctx && ctx.state === 'suspended') {
    // Allowed after any earlier click on the page; otherwise the first click plays it.
    void ctx.resume().then(() => {
      if (!current && pending) next()
    })
    void load(line).catch(() => undefined)
    return
  }
  if (current) void load(line).catch(() => undefined) // ready by the time it plays
  else next()
}

/** Silence now, and forget the waiting line. */
export function stop() {
  pending = null
  token++
  try {
    current?.source?.stop()
  } catch {
    // Already stopped.
  }
  current = null
  set({ speaking: false })
  publish(0)
}

export function setOn(on: boolean) {
  try {
    localStorage.setItem(STORAGE_KEY, on ? 'on' : 'off')
  } catch {
    // Remembered for this visit only.
  }
  if (!on) stop()
  else unlock()
  set({ on })
}

// ---------------------------------------------------------------- the level, for lip-sync

let level = 0
const levelListeners = new Set<(level: number) => void>()
let metering = false

function publish(value: number) {
  if (Math.abs(value - level) < 0.02 && !(value === 0 && level !== 0)) return
  level = value
  for (const listener of levelListeners) listener(value)
}

function meter() {
  if (metering || !analyser) return
  metering = true
  const data = new Float32Array(analyser.fftSize)
  const tick = () => {
    if (!analyser || !current?.source) {
      metering = false
      publish(0)
      return
    }
    analyser.getFloatTimeDomainData(data)
    let sum = 0
    for (const sample of data) sum += sample * sample
    const rms = Math.sqrt(sum / data.length)
    // Never quite 0 while a line plays, so the mouth stays on between words.
    publish(Math.max(0.03, Math.min(1, rms * 5)))
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

/** Follow the speaking level (0..1). Returns the unsubscribe function. */
export function subscribeLevel(listener: (level: number) => void): () => void {
  levelListeners.add(listener)
  return () => {
    levelListeners.delete(listener)
  }
}

/** The speaking level as state. Use it in a small component (it updates many times a second). */
export function useVoiceLevel(): number {
  const [value, setValue] = useState(level)
  useEffect(() => subscribeLevel(setValue), [])
  return value
}

// ---------------------------------------------------------------- the hook

export interface Voice {
  /** The server can speak (a VoiceLab key is set). False: render no voice controls. */
  available: boolean
  /** The visitor has not muted Centrix. */
  on: boolean
  toggle: () => void
  speak: (text: string, lang: Lang, mood?: CentrixMood) => void
  stop: () => void
  /** A line is loading or playing. */
  speaking: boolean
}

/** Centrix's voice. The level for the LED mouth is `useVoiceLevel()`, kept apart so a page does
 * not re-render many times a second. */
export function useVoice(): Voice {
  useEffect(() => {
    void loadMeta()
  }, [])
  const snapshot = useSyncExternalStore(subscribe, () => state)
  return {
    available: snapshot.available,
    on: snapshot.on,
    speaking: snapshot.speaking,
    toggle: () => setOn(!state.on),
    speak,
    stop,
  }
}

/** A chat answer as speech: no markdown, and at most about MAX_SPOKEN characters, cut at the
 * end of a sentence. */
export function spokenText(markdown: string): string {
  const plain = markdown
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/^\s{0,3}#{1,6}\s+/gm, '')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*>\s?/gm, '')
    .replace(/(\*\*|__|\*|_|~~)(.+?)\1/g, '$2')
    .replace(/\|/g, ' ')
    .replace(/\s*→\s*/g, ', ')
    .replace(/\s+/g, ' ')
    .trim()
  if (plain.length <= MAX_SPOKEN) return plain
  const head = plain.slice(0, MAX_SPOKEN)
  const end = Math.max(head.lastIndexOf('. '), head.lastIndexOf('! '), head.lastIndexOf('? '), head.lastIndexOf('… '))
  if (end > MAX_SPOKEN * 0.35) return head.slice(0, end + 1)
  const space = head.lastIndexOf(' ')
  return `${head.slice(0, space > 0 ? space : MAX_SPOKEN - 1)}…`
}

/** The language a chat answer is written in (answers keep the language they were asked in,
 * whatever the screen shows now): Cyrillic is Russian; Latin with o‘/g‘ or common Uzbek words
 * is Uzbek; other Latin text follows the screen, English when the screen is Russian. */
export function textLang(text: string, screen: Lang): Lang {
  const cyrillic = (text.match(/[\u0400-\u04ff]/g) ?? []).length
  const latin = (text.match(/[a-z]/gi) ?? []).length
  if (cyrillic > latin) return 'ru'
  if (/[oOgG][\u2018\u2019\u02bb'`]|\b(va|bilan|uchun|kerak|emas|bo\S?lad)/.test(text)) return 'uz'
  return screen === 'ru' ? 'en' : screen
}

// ---------------------------------------------------------------- speech to text: the recorder

/** The longest recording, and the quiet that ends one after the owner has spoken. */
export const MAX_RECORDING_MS = 60_000
const SILENCE_MS = 4_000
/** Quiet from the start, before a word: a little longer, to gather one's thoughts. */
const FIRST_WORD_MS = 7_000
/** VoiceLab hears at least half a second. */
const MIN_RECORDING_MS = 700
const LOUD = 0.045

export type RecorderStatus = 'idle' | 'starting' | 'recording'
export type RecorderProblem = 'denied' | 'nomic' | 'short' | 'failed'

export interface Recorder {
  /** The browser can record and the server can hear. False: render no mic. */
  supported: boolean
  status: RecorderStatus
  /** The microphone level, 0..1, while recording. */
  level: number
  problem: RecorderProblem | null
  start: () => void
  /** Ends the recording; `onDone` gets the audio. */
  stop: () => void
  /** Ends it and throws the audio away. */
  cancel: () => void
}

function canRecord(): boolean {
  return typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined'
}

/** WebM/Opus where the browser has it; else what it records by default (MP4/AAC on Safari). */
function recordingType(): string | undefined {
  for (const type of ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']) {
    if (MediaRecorder.isTypeSupported?.(type)) return type
  }
  return undefined
}

/**
 * Records the owner from the microphone. It stops on `stop()`, after SILENCE_MS of quiet once
 * they have spoken, or at MAX_RECORDING_MS, and hands the audio to `onDone`. A level meter
 * (an AnalyserNode on the microphone) drives the live bar and the silence check.
 */
export function useRecorder(onDone: (audio: Blob) => void): Recorder {
  useEffect(() => {
    void loadMeta()
  }, [])
  const snapshot = useSyncExternalStore(subscribe, () => state)
  const [status, setStatus] = useState<RecorderStatus>('idle')
  const [level, setLevel] = useState(0)
  const [problem, setProblem] = useState<RecorderProblem | null>(null)
  const sessionRef = useRef({
    recorder: null as MediaRecorder | null,
    stream: null as MediaStream | null,
    context: null as AudioContext | null,
    frame: 0,
    keep: true,
    started: 0,
    onDone,
  })
  useEffect(() => {
    sessionRef.current.onDone = onDone
  })

  const release = () => {
    const session = sessionRef.current
    cancelAnimationFrame(session.frame)
    session.stream?.getTracks().forEach((track) => track.stop())
    void session.context?.close().catch(() => undefined)
    session.stream = null
    session.context = null
    setLevel(0)
  }

  const finish = (keep: boolean) => {
    const session = sessionRef.current
    session.keep = keep
    const recorder = session.recorder
    if (recorder && recorder.state !== 'inactive') recorder.stop()
    else {
      release()
      setStatus('idle')
    }
  }

  useEffect(() => {
    const session = sessionRef.current
    return () => {
      session.keep = false
      if (session.recorder && session.recorder.state !== 'inactive') session.recorder.stop()
      cancelAnimationFrame(session.frame)
      session.stream?.getTracks().forEach((track) => track.stop())
      void session.context?.close().catch(() => undefined)
    }
  }, [])

  const start = () => {
    if (status !== 'idle' || !canRecord()) return
    const session = sessionRef.current
    stop() // Centrix stops talking to listen
    setProblem(null)
    setStatus('starting')
    navigator.mediaDevices
      .getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } })
      .then((stream) => {
        session.stream = stream
        const type = recordingType()
        const recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined)
        const chunks: Blob[] = []
        recorder.ondataavailable = (event) => {
          if (event.data.size) chunks.push(event.data)
        }
        recorder.onstop = () => {
          const long = performance.now() - session.started >= MIN_RECORDING_MS
          release()
          session.recorder = null
          setStatus('idle')
          if (!session.keep) return
          if (!long || !chunks.length) return setProblem('short')
          session.onDone(new Blob(chunks, { type: recorder.mimeType || type || 'audio/webm' }))
        }
        session.recorder = recorder
        session.keep = true
        session.started = performance.now()
        recorder.start(250)
        setStatus('recording')

        // The level meter and the silence check.
        const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
        if (!Ctor) return
        const ctx = new Ctor()
        session.context = ctx
        const meterNode = ctx.createAnalyser()
        meterNode.fftSize = 1024
        ctx.createMediaStreamSource(stream).connect(meterNode)
        const data = new Float32Array(meterNode.fftSize)
        let spoke = false
        let lastLoud = performance.now()
        let shown = 0
        const tick = () => {
          if (session.recorder !== recorder || recorder.state === 'inactive') return
          meterNode.getFloatTimeDomainData(data)
          let sum = 0
          for (const sample of data) sum += sample * sample
          const rms = Math.sqrt(sum / data.length)
          const now = performance.now()
          if (rms > LOUD) {
            spoke = true
            lastLoud = now
          }
          const value = Math.min(1, rms * 6)
          if (Math.abs(value - shown) > 0.03) {
            shown = value
            setLevel(value)
          }
          const quiet = now - lastLoud
          if (now - session.started >= MAX_RECORDING_MS || quiet >= (spoke ? SILENCE_MS : FIRST_WORD_MS)) {
            finish(spoke)
            if (!spoke) setProblem('short')
            return
          }
          session.frame = requestAnimationFrame(tick)
        }
        session.frame = requestAnimationFrame(tick)
      })
      .catch((error: unknown) => {
        release()
        setStatus('idle')
        const name = error instanceof DOMException ? error.name : ''
        setProblem(
          name === 'NotAllowedError' || name === 'SecurityError'
            ? 'denied'
            : name === 'NotFoundError' || name === 'OverconstrainedError'
              ? 'nomic'
              : 'failed',
        )
      })
  }

  return {
    supported: snapshot.available && canRecord(),
    status,
    level,
    problem,
    start,
    stop: () => finish(true),
    cancel: () => finish(false),
  }
}
