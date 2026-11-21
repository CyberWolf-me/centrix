import { useTranslation } from 'react-i18next'

/** "2026-11-17" as people write it: "2026-yil 17-noyabr", "17 ноября 2026 г.". */
export function useLongDate() {
  const { t } = useTranslation()
  return (iso: string) => {
    const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
    if (!match) return iso
    const [, y, m, d] = match
    return t('date.long', { y, d: String(Number(d)), m: t(`date.m${Number(m)}`) })
  }
}
