import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/brand/logo'
import { LANGUAGES } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** The logo as a link home. */
export function Wordmark({ tone = 'light', className }: { tone?: 'light' | 'dark'; className?: string }) {
  return (
    <Link
      to="/"
      translate="no"
      aria-label="Centrix"
      className={cn('group inline-flex rounded-full transition-transform active:scale-[0.97]', className)}
    >
      <Logo tone={tone} />
    </Link>
  )
}

/**
 * Uzbek, Russian or English. `compact` always shows the short forms, for narrow bars; otherwise
 * the full names show from the `sm` width up and the short forms below it.
 */
export function LanguageSwitch({
  tone = 'light',
  compact = false,
  className,
}: {
  tone?: 'light' | 'dark'
  compact?: boolean
  className?: string
}) {
  const { i18n, t } = useTranslation()
  return (
    <div
      role="group"
      aria-label={t('common.language')}
      className={cn(
        'inline-flex shrink-0 rounded-full p-1 text-sm',
        tone === 'dark' ? 'bg-white/10' : 'bg-ink/[0.06]',
        className,
      )}
    >
      {LANGUAGES.map(([code, name, short]) => {
        const active = i18n.language === code
        return (
          <button
            key={code}
            type="button"
            lang={code}
            aria-pressed={active}
            aria-label={name}
            title={name}
            onClick={() => void i18n.changeLanguage(code)}
            className={cn(
              'rounded-full font-medium transition-colors',
              compact ? 'min-w-9 px-2.5 py-1 text-[0.8rem]' : 'min-w-10 px-3 py-1.5 sm:px-3.5',
              active
                ? 'bg-white text-ink shadow-[0_1px_2px_rgb(20_24_51/0.12)]'
                : tone === 'dark'
                  ? 'text-white/70 hover:text-white'
                  : 'text-quiet hover:text-ink',
            )}
          >
            {compact ? (
              short
            ) : (
              <>
                <span className="sm:hidden">{short}</span>
                <span className="hidden sm:inline">{name}</span>
              </>
            )}
          </button>
        )
      })}
    </div>
  )
}
