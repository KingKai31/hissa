import { endonym, LANGS, useI18n, type Lang } from '@/i18n'
import { cn } from '@/lib/cn'

/** Each language is named in its own script, so it can be found from any other. */
export function LanguageSwitcher({ className }: { className?: string }) {
  const { lang, setLang, t } = useI18n()
  return (
    <select
      aria-label={t('language')}
      value={lang}
      onChange={(e) => setLang(e.target.value as Lang)}
      className={cn('min-h-touch rounded-field border border-border-strong bg-surface px-2 text-sm text-text-primary', className)}
    >
      {LANGS.map((l) => (
        <option key={l} value={l} lang={l}>{endonym(l)}</option>
      ))}
    </select>
  )
}
