/* The explainer page, open without signing in. */
import { buttonVariants } from '@/components/ui/button'
import { LanguageSwitcher } from '@/components/hissa/language-switcher'
import { useI18n } from '@/i18n'

const STEPS = [
  ['landing.recordTitle', 'landing.recordText'],
  ['landing.readingTitle', 'landing.readingText'],
  ['landing.nextTitle', 'landing.nextText'],
] as const

export default function Landing() {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-2xl px-4 py-10">
      <div className="mb-4 flex justify-end"><LanguageSwitcher /></div>
      <h1 className="page-title">{t('app')}</h1>
      <p className="mt-2 text-lg">{t('landing.lead')}</p>
      <ol className="mt-8 border-t border-border">
        {STEPS.map(([title, text]) => (
          <li key={title} className="border-b border-border py-4">
            <h2 className="card-title">{t(title)}</h2>
            <p className="text-text-secondary">{t(text)}</p>
          </li>
        ))}
      </ol>
      <a href="/" className={`${buttonVariants({ variant: 'primary' })} mt-8`}>{t('signIn')}</a>
      <p className="mt-4 text-sm text-text-secondary">{t('landing.synthetic')}</p>
    </main>
  )
}
