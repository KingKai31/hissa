import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { LANG_KEY, readLang } from '@/lib/lang'
import { CaseOverview } from '@/screens/overview/case-overview'
import { StopSummary } from '@/screens/overview/stop-control'
import { I18nProvider, LANGS } from '.'

afterEach(() => vi.unstubAllGlobals())

it('reads the persisted language and falls back to English', () => {
  const stored = (value: string | null) => vi.stubGlobal('localStorage', { getItem: (k: string) => (k === LANG_KEY ? value : null) })
  stored('mr')
  expect(readLang()).toBe('mr')
  stored('xx')
  expect(readLang()).toBe('en')
})

it.each(LANGS.filter((l) => l !== 'en'))('%s leaves no English words of our own on the overview', (lang) => {
  const noop = () => {}
  const data = {
    deceasedName: null,
    dateOfDeath: 'not recorded',
    state: { state: 'notice', stop: null, transitions: [{ to_state: 'packet_ready', guard_met: false }, { to_state: 'withdrawn', guard_met: true }] },
    checks: { ran: ['A'], not_run: [], reasons: {} },
    parcel: null,
    block: 'BLOCKED_NO_RESULT' as const,
  }
  const out = renderToStaticMarkup(
    <I18nProvider lang={lang}>
      <CaseOverview caseId="c" query={{ data, isError: false, error: null, fetchStatus: 'idle', refetch: noop }} onMove={noop} onStop={noop} onRunChecks={noop} onDeclareParcel={noop} />
      <StopSummary stop={{ stop_state: 'referred', reason: null, stopped_at: '' }} />
      <RefusalNotice refusal={{ code: 'X', reason: '—', rests_on: null, resolving_document: null }} />
      <Suspended suspends={[{ code: 'x', reason: '—', blocks: [] }]} />
    </I18nProvider>,
  )
  // Machine codes are shown on purpose, in their own elements; strip those and the markup.
  const words = out.replace(/<(code|small)[^>]*>.*?<\/\1>|<(p|span) class="code-badge[^"]*">.*?<\/\2>/g, ' ').replace(/<[^>]+>/g, ' ').replaceAll('Hissa', ' ') // the product's name
  expect(words.match(/[A-Za-z]{3,}/g)).toBeNull()
})
