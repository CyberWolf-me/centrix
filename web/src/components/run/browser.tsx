// The browser window: what Centrix is looking at right now. Every address, title, query, result
// and passage here is what the run really sent or read (the server's events); nothing is made up.
// The figure Centrix takes is highlighted where the page writes it.

import { motion, useReducedMotion } from 'motion/react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowLeft, ArrowRight, Globe, Lock, RotateCw, Search, ShieldCheck, TriangleAlert } from 'lucide-react'
import { Centrix } from '@/components/brand/centrix'
import type { StatFigure } from '@/lib/events'
import { brandLogo, brandOf } from '@/lib/brands'
import { number } from '@/lib/format'
import { cn } from '@/lib/utils'
import { afterColon, type Beat, host } from './model'
import { statText, Window } from './windows'

const TILE = ['#1463ff', '#7c5cff', '#2e90fa', '#0d1b2a', '#0a47c2', '#5b3fe0']

export function Favicon({ domain, size = 16 }: { domain: string; size?: number }) {
  const name = domain.replace(/^www\./, '')
  let hash = 0
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0
  const stat = name.endsWith('stat.uz')
  const brand = brandOf(name)
  if (brand) return <img src={brandLogo(brand)} alt="" width={size} height={size} className="inline-block shrink-0 rounded-[4px] bg-white object-cover" style={{ width: size, height: size }} />
  return (
    <span
      aria-hidden="true"
      className="inline-grid shrink-0 place-items-center rounded-[4px] font-bold text-white uppercase"
      style={{ width: size, height: size, fontSize: size * 0.6, background: stat ? '#1f5fbf' : TILE[hash % TILE.length] }}
    >
      {name.charAt(0) || '·'}
    </span>
  )
}

/** Text with figures lightly marked, and `strong` (how the page writes the taken figure) highlighted. */
function Marked({ text, strong }: { text: string; strong?: string | null }) {
  const parts: ReactNode[] = []
  if (strong && text.includes(strong)) {
    const at = text.indexOf(strong)
    parts.push(<Light key="a" text={text.slice(0, at)} />)
    parts.push(
      <mark key="b" data-anchor="browser-figure" className="rounded-[4px] bg-violet px-1 py-0.5 font-semibold text-white">
        {strong}
      </mark>,
    )
    parts.push(<Light key="c" text={text.slice(at + strong.length)} />)
    return <>{parts}</>
  }
  return <Light text={text} />
}

function Light({ text }: { text: string }) {
  const pieces = text.split(/(\d[\d\s.,]*\d|\d)/g)
  return (
    <>
      {pieces.map((piece, i) =>
        i % 2 === 1 ? (
          <span key={i} className="rounded-[3px] bg-violet-wash px-0.5 text-violet-ink">
            {piece}
          </span>
        ) : (
          piece
        ),
      )}
    </>
  )
}

function Bar({ url, secure, search, loading }: { url: string; secure: boolean; search: boolean; loading: boolean }) {
  return (
    <div className="relative flex h-10 shrink-0 items-center gap-2 border-b border-line bg-white px-3">
      <ArrowLeft className="size-3.5 text-quiet/60" aria-hidden="true" />
      <ArrowRight className="size-3.5 text-quiet/40" aria-hidden="true" />
      <RotateCw className={cn('size-3.5 text-quiet/60', loading && 'animate-spin')} aria-hidden="true" />
      <div data-anchor="browser-url" className="flex h-7 min-w-0 flex-1 items-center gap-1.5 rounded-full bg-frost px-3">
        {search ? (
          <Search className="size-3.5 shrink-0 text-quiet" aria-hidden="true" />
        ) : secure ? (
          <Lock className="size-3 shrink-0 text-quiet" aria-hidden="true" />
        ) : (
          <Globe className="size-3.5 shrink-0 text-quiet" aria-hidden="true" />
        )}
        <span className="mono min-w-0 truncate text-[0.74rem] text-ink">{url}</span>
      </div>
      {loading && (
        <motion.span
          className="absolute bottom-[-1px] left-0 h-[2px] bg-violet"
          initial={{ width: '6%' }}
          animate={{ width: '86%' }}
          transition={{ duration: 1.6, ease: 'easeOut' }}
        />
      )}
    </div>
  )
}

function shortUrl(url: string | null | undefined): string {
  if (!url) return ''
  return url.replace(/^https?:\/\/(www\.)?/, '')
}

export function BrowserWindow({
  beat,
  inBeat,
  active,
  waiting,
  className,
}: {
  /** The latest beat that belongs to the browser, or null before the first. */
  beat: Beat | null
  inBeat: number
  active: boolean
  waiting: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const act = beat?.act
  const type = beat?.type
  let tabTitle = t('run.browser.newtab')
  let tabDomain = ''
  let url = ''
  let search = false
  let loading = false
  let body: ReactNode

  if (!act || !type) {
    body = (
      <div className="grid h-full place-items-center">
        <div className="flex flex-col items-center gap-3 text-quiet">
          <Centrix mood="idle" size={64} />
          <p className="text-[0.85rem]">{t('run.browser.ready')}</p>
        </div>
      </div>
    )
  } else if (type === 'search' || type === 'results') {
    const query = act.query ?? afterColon(act.text).replace(/\s*\([^)]*\)$/, '')
    const typed = type === 'search' && !still ? query.slice(0, Math.floor(inBeat / 32)) : query
    const results = type === 'results' ? (act.results ?? []) : []
    search = true
    loading = type === 'search'
    url = query
    tabTitle = query
    body = (
      <div className="h-full overflow-hidden px-5 py-4">
        <div data-anchor="browser-search" className="flex items-center gap-2 rounded-2xl border border-line bg-white px-4 py-2.5 shadow-card">
          <Search className="size-4 text-quiet" aria-hidden="true" />
          <span className="text-[0.95rem] text-ink">
            {typed}
            {type === 'search' && <span className="ml-0.5 inline-block h-4 w-[2px] translate-y-0.5 animate-caret bg-violet" />}
          </span>
        </div>
        {act.sites && act.sites.length > 0 && (
          <p className="mt-2 flex flex-wrap items-center gap-1.5 text-[0.72rem] text-quiet">
            {t('run.browser.within')}
            {act.sites.map((site) => (
              <span key={site} className="mono rounded-full bg-frost px-2 py-0.5 text-ink">
                {site}
              </span>
            ))}
          </p>
        )}
        {type === 'search' ? (
          <div className="mt-4 space-y-3" aria-hidden="true">
            {[0, 1, 2].map((i) => (
              <div key={i} className="space-y-1.5">
                <div className="h-3 w-2/5 animate-pulse rounded bg-frost" />
                <div className="h-3 w-4/5 animate-pulse rounded bg-frost" />
              </div>
            ))}
          </div>
        ) : results.length === 0 ? (
          <p className="mt-6 text-center text-[0.85rem] text-quiet">{t('run.browser.noresults')}</p>
        ) : (
          <>
            <p className="mt-3 text-[0.72rem] text-quiet">{t('run.browser.results', { n: results.length })}</p>
            <ol className="mt-2 space-y-2.5">
              {results.slice(0, 6).map((r, i) => (
                <motion.li
                  key={r.url}
                  data-anchor={i === 0 ? 'browser-result' : undefined}
                  initial={still ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.12, duration: 0.3 }}
                  className="min-w-0"
                >
                  <div className="flex items-center gap-1.5 text-[0.7rem] text-quiet">
                    <Favicon domain={r.domain} size={14} />
                    <span className="mono truncate">{shortUrl(r.url)}</span>
                    {r.trusted && <ShieldCheck className="size-3 shrink-0 text-brand-ink" aria-label={t('run.browser.trusted')} />}
                  </div>
                  <p className="truncate text-[0.88rem] font-medium text-[#1f5fbf]">{r.title}</p>
                  {r.snippet && <p className="line-clamp-1 text-[0.72rem] text-quiet">{snippet(r.snippet, r.title)}</p>}
                </motion.li>
              ))}
            </ol>
          </>
        )}
      </div>
    )
  } else if (type === 'open') {
    url = shortUrl(act.url)
    tabDomain = act.domain ?? host(act.url)
    tabTitle = tabDomain
    loading = true
    body = (
      <div className="space-y-3 px-6 py-6" aria-hidden="true">
        <div className="h-5 w-3/5 animate-pulse rounded bg-frost" />
        {[0, 1, 2, 3, 4].map((i) => (
          <div key={i} className="h-3 animate-pulse rounded bg-frost" style={{ width: `${90 - i * 9}%` }} />
        ))}
      </div>
    )
  } else if (type === 'failed') {
    url = shortUrl(act.url) || act.query || ''
    tabDomain = act.domain ?? host(act.url)
    tabTitle = tabDomain || t('run.browser.failed')
    body = (
      <div className="grid h-full place-items-center px-6 text-center">
        <div>
          <TriangleAlert className="mx-auto size-8 text-gold" aria-hidden="true" />
          <p className="mt-2 font-heading text-[1.05rem] font-semibold">{t('run.browser.failed')}</p>
          <p className="mono mt-1 text-[0.75rem] text-quiet">{tabDomain}</p>
          <p className="mt-2 text-[0.82rem] text-quiet">{t('run.browser.failedHint')}</p>
        </div>
      </div>
    )
  } else if (type === 'stat') {
    const figure = act.figures?.[0] as StatFigure | undefined
    url = shortUrl(act.url) || 'stat.uz'
    tabDomain = act.domain ?? 'stat.uz'
    tabTitle = act.title ?? 'stat.uz'
    const shown = figure ? statText(figure) : null
    body = (
      <div className="h-full overflow-hidden">
        <div className="flex items-center gap-2 bg-[#1f5fbf] px-5 py-2.5 text-white">
          <Favicon domain="stat.uz" size={18} />
          <span className="text-[0.8rem] font-semibold">{t('run.browser.stat.agency')}</span>
        </div>
        <div className="px-5 py-4">
          <p className="font-heading text-[1.05rem] font-semibold text-ink">{figure?.label ?? act.text}</p>
          {figure && shown && (
            <table className="mt-3 w-full border-collapse text-[0.78rem]">
              <thead>
                <tr className="text-left text-quiet">
                  <th className="border-b border-line py-1.5 font-medium">{t('run.browser.stat.place')}</th>
                  <th className="border-b border-line py-1.5 font-medium">{t('run.browser.stat.period')}</th>
                  <th className="border-b border-line py-1.5 text-right font-medium">{t('run.browser.stat.value')}</th>
                </tr>
              </thead>
              <tbody className="num">
                {figure.previous && (
                  <tr className="text-quiet">
                    <td className="border-b border-line py-1.5">{figure.place}</td>
                    <td className="border-b border-line py-1.5">{figure.previous.period}</td>
                    <td className="border-b border-line py-1.5 text-right">{number(figure.previous.value, figure.previous.value < 1000 && !Number.isInteger(figure.previous.value) ? 1 : 0)}</td>
                  </tr>
                )}
                <tr>
                  <td className="py-1.5 font-medium">{figure.place}</td>
                  <td className="py-1.5 font-medium">{figure.period}</td>
                  <td className="py-1.5 text-right">
                    <mark data-anchor="browser-figure" className="rounded-[4px] bg-violet px-1.5 py-0.5 font-semibold text-white">
                      {shown.value}
                    </mark>
                  </td>
                </tr>
              </tbody>
            </table>
          )}
          {figure && <p className="mt-2 text-[0.72rem] text-quiet">{figure.unit}</p>}
        </div>
      </div>
    )
  } else {
    // A page read, or a figure taken from it.
    const fact = type === 'fact' ? act.fact : undefined
    const domain = fact?.domain ?? act.domain ?? host(act.url)
    url = shortUrl(fact?.url ?? act.url)
    tabDomain = domain
    tabTitle = fact?.title || act.title || domain
    const text = fact?.quote ?? act.excerpt
    body = (
      <div className="h-full overflow-hidden px-6 py-5">
        <div className="flex items-center gap-2 text-[0.72rem] text-quiet">
          <Favicon domain={domain} size={16} />
          <span className="mono">{domain}</span>
          {(act.trusted ?? true) ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-brand-wash px-2 py-0.5 text-brand-ink">
              <ShieldCheck className="size-3" aria-hidden="true" />
              {t('run.browser.trusted')}
            </span>
          ) : (
            <span className="rounded-full bg-gold-wash px-2 py-0.5 text-gold-ink">{t('run.browser.offlist')}</span>
          )}
        </div>
        <h3 className="mt-2 line-clamp-2 font-heading text-[1.15rem] leading-snug font-semibold text-ink">
          {(fact?.title || act.title || domain).replace(/\s—\s[^—]+$/, '')}
        </h3>
        {text ? (
          <div className="relative mt-3 rounded-xl border border-line bg-cloud px-4 py-3">
            <p className="mb-1 text-[0.66rem] font-semibold tracking-wide text-quiet uppercase">
              {fact ? t('run.browser.taking') : t('run.browser.passage')}
            </p>
            <p className="text-[0.86rem] leading-relaxed text-ink">
              <Marked text={text} strong={fact?.figure} />
            </p>
            {fact && (
              <p className="mt-2 border-t border-line pt-2 text-[0.75rem] text-quiet">
                {fact.label}
              </p>
            )}
          </div>
        ) : (
          <div className="mt-4 space-y-2" aria-hidden="true">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="h-3 rounded bg-frost" style={{ width: `${92 - i * 11}%` }} />
            ))}
          </div>
        )}
        {!fact && !still && (
          <motion.div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-6 h-8 rounded-md bg-violet/8"
            initial={{ top: 96 }}
            animate={{ top: [96, 190, 140] }}
            transition={{ duration: 3, ease: 'easeInOut' }}
          />
        )}
      </div>
    )
  }

  return (
    <Window
      id="browser"
      title={t('run.win.browser')}
      icon={<Globe className="size-4" aria-hidden="true" />}
      status={
        <span className="inline-flex max-w-[22rem] items-center gap-1.5">
          {tabDomain && <Favicon domain={tabDomain} size={13} />}
          <span className="truncate">{tabTitle}</span>
        </span>
      }
      active={active}
      className={className}
      bodyClassName="flex flex-col"
    >
      <Bar url={url || 'centrix://new-tab'} secure={!search && url.length > 0} search={search} loading={loading || (waiting && type === 'open')} />
      <div className="relative min-h-0 flex-1 bg-white">{body}</div>
    </Window>
  )
}

/** A result's snippet without the "Title: ..." echo and markdown marks some search APIs add. */
function snippet(text: string, title: string): string {
  const clean = (t: string) => t.replace(/[#*_`>|]+/g, ' ').replace(/\s+/g, ' ').trim()
  const body = clean(text).replace(/^Title:\s*/, '')
  const head = clean(title)
  return head && body.startsWith(head) ? body.slice(head.length).replace(/^[\s:-]+/, '') : body
}
