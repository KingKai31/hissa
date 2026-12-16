/* The components that carry the product, with synthetic text. */
import { EPISTEMIC, EpistemicBadge } from '@/components/hissa/epistemic-badge'
import { EvidenceCard } from '@/components/hissa/evidence-card'
import { MutationBanner } from '@/components/hissa/mutation-banner'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { I18nProvider } from '@/i18n'

export function CoreComponents() {
  return (
    <div className="flex flex-col gap-6 py-6">
      <RefusalNotice refusal={{ code: 'SAMPLE_UNSETTLED_POINT', reason: 'Sample: the law on this point is not settled, so no result is worked out.', rests_on: 'Sample provision, section 0(0)', resolving_document: null }} />
      <Suspended suspends={[{ code: 'SAMPLE_SUSPEND', reason: 'Sample: a notice period is running.', blocks: ['packet'] }]} />
      <EvidenceCard lines={['Sample: a document exists.', 'Sample: an office recorded it.', 'Sample: its legal truth is not settled.']} />
      <MutationBanner banner={{ title: 'Sample mutation note', body: 'Synthetic text.', quotes: [{ source: 'Sample v. Sample (0000)', text: 'Placeholder sentence standing where a judgment is quoted.' }, { source: 'Another Sample v. State (0000)', text: 'Second placeholder sentence.' }] }} />
      {(['en', 'kn', 'mr'] as const).map((lang) => (
        <I18nProvider key={lang} lang={lang}>
          <ul className="flex flex-wrap gap-2">{EPISTEMIC.map((s) => <li key={s}><EpistemicBadge state={s} /></li>)}</ul>
        </I18nProvider>
      ))}
    </div>
  )
}
