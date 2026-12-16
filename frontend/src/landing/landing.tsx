/* The explainer page, open without signing in. */
import { RefusalNotice } from '@/components/hissa/refusal'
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
    <main className="shell py-12">
      <div className="mb-4 flex justify-end"><LanguageSwitcher /></div>
      <h1 className="page-title">{t('app')}</h1>
      <p className="mt-3 max-w-3xl text-xl">{t('app.purpose')}</p>
      <a href="/" className={`${buttonVariants({ variant: 'primary' })} mt-6`}>{t('signIn')}</a>
      <ol className="mt-12 grid gap-6 sm:grid-cols-3">
        {STEPS.map(([title, text]) => (
          <li key={title} className="border-t border-border pt-4">
            <h2 className="font-semibold">{t(title)}</h2>
            <p className="mt-1 text-sm text-text-secondary">{t(text)}</p>
          </li>
        ))}
      </ol>
      <h2 className="card-title mt-12">{t('landing.example')}</h2>
      <RefusalNotice translated refusal={{
        code: 'SCHEDULED_TRIBE_EXCLUDED',
        reason: t('landing.exampleReason'),
        rests_on: 'Hindu Succession Act 1956 s.2(2).',
        resolving_document: t('landing.exampleSettles'),
      }} />
      <p className="mt-6 text-sm text-text-secondary">{t('landing.synthetic')}</p>
    </main>
  )
}
