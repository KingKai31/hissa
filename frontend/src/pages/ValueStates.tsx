import { CheckOutcome } from '@/components/hissa/check-outcome'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { StatusBadge } from '@/components/hissa/status-badge'
import { ConfirmedValue, ProposedValue } from '@/components/hissa/values'
import { I18nProvider, useI18n, type Lang } from '@/i18n'

// Synthetic data only. `?lang=en|kn|mr` picks the language.
const param = new URLSearchParams(location.search).get('lang')
const lang: Lang = param === 'kn' || param === 'mr' ? param : 'en'

const query = (over: Partial<LoadQuery<string[]>>): LoadQuery<string[]> => ({
  data: undefined,
  isError: false,
  error: null,
  fetchStatus: 'fetching',
  refetch: () => {},
  ...over,
})

const LOADS = [
  query({}),
  query({ data: [], fetchStatus: 'idle' }),
  query({ isError: true, error: { reason: 'UNREACHABLE' }, fetchStatus: 'idle' }),
  query({ fetchStatus: 'paused' }),
]

function Samples() {
  const { code } = useI18n()
  const label = code('field.survey_number')
  return (
    <div data-shot="samples" className="space-y-4 bg-bg">
      <div data-shot="values" className="grid items-start gap-4 bg-bg p-2 sm:grid-cols-2">
        <ProposedValue label={label} value="181/2" source={{ documentName: code('KA_RTC'), page: 1, printedText: '181/2' }} />
        <ConfirmedValue label={label} value="181/2" operator="R. Gowda" confirmedAt="2026-12-13T10:00:00+05:30" />
      </div>
      <div className="grid items-start gap-4 p-2 sm:grid-cols-3">
        <CheckOutcome check="A" state="examined" />
        <CheckOutcome check="D" state="cannot-run" reason={code('notRun.no document has a machine reading of any name')} />
        <div data-shot="lapsed">
          <CheckOutcome check="G" state="lapsed" onRerun={() => {}} />
        </div>
      </div>
      <div className="flex flex-wrap items-start gap-2 p-2">
        <StatusBadge value="DRAFT" />
        <StatusBadge value="DOCUMENT_SUPPORTED" tone="accent" />
        <StatusBadge value="STOPPED_DISPUTE_DECLARED" tone="warning" />
      </div>
      <div className="grid items-start gap-4 p-2 sm:grid-cols-2">
        {LOADS.map((q, i) => (
          <Load key={i} query={q} empty="noDocuments" isEmpty={(d) => d.length === 0}>
            {() => null}
          </Load>
        ))}
      </div>
    </div>
  )
}

export function ValueStates() {
  return (
    <I18nProvider lang={lang}>
      <Samples />
    </I18nProvider>
  )
}
