import { useTranslation } from 'react-i18next'
import { ContinuousTabs } from '@/components/watermelon/continuous-tabs'
import { LANGUAGES } from '@/lib/i18n'

/** Uzbek, Russian or English, as a sliding pill. */
export function LanguageSwitch({ size = 'md', className }: { size?: 'sm' | 'md'; className?: string }) {
  const { i18n, t } = useTranslation()
  return (
    <ContinuousTabs
      label={t('common.language')}
      size={size}
      className={className}
      value={i18n.language}
      onChange={(code) => void i18n.changeLanguage(code)}
      tabs={LANGUAGES.map(([code, name, short]) => ({ id: code, label: short, title: name, lang: code }))}
    />
  )
}
