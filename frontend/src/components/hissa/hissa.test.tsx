import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { I18nProvider } from '@/i18n'
import { CheckOutcome } from './check-outcome'
import { Load, type LoadQuery } from './load'
import { StatusBadge } from './status-badge'
import { ConfirmedValue, ProposedValue } from './values'

const html = (node: React.ReactNode, lang: 'en' | 'kn' | 'mr' = 'en') =>
  renderToStaticMarkup(<I18nProvider lang={lang}>{node}</I18nProvider>)

it('proposed cites its source; confirmed names who and when', () => {
  const proposed = html(<ProposedValue label="L" value="V" source={{ documentName: 'RTC', page: 3 }} />)
  expect(proposed).toContain('border-dashed')
  expect(proposed).toContain('RTC</cite> · Page 3')
  const confirmed = html(<ConfirmedValue label="L" value="V" operator="Op" confirmedAt="2026-12-13T23:00:00Z" />)
  expect(confirmed).not.toContain('dashed')
  expect(confirmed).toContain('Op · ')
  expect(confirmed).toContain('14 Dec 2026') // the date in India, not in UTC
})

it.each(['en', 'kn', 'mr'] as const)('lapsed is ochre, offers a re-run and is never danger (%s)', (lang) => {
  const out = html(<CheckOutcome check="G" state="lapsed" onRerun={() => {}} />, lang)
  expect(out).toContain('bg-warning-subtle')
  expect(out).toContain('<button')
  expect(out).not.toContain('danger')
  expect(out).not.toContain('role="alert"')
})

it('badge puts the code beneath the label', () => {
  expect(html(<StatusBadge value="DRAFT" />)).toMatch(/Draft<\/span><small[^>]*>DRAFT/)
})

const base: LoadQuery<number[]> = { data: undefined, isError: false, error: null, fetchStatus: 'fetching', refetch: () => {} }
it.each([
  ['loading', base],
  ['offline', { ...base, fetchStatus: 'paused' as const }],
  ['error', { ...base, isError: true, error: { reason: 'NOPE' } }],
  ['empty', { ...base, data: [] }],
])('Load renders %s', (state, query) => {
  const out = html(
    <Load query={query} empty="noDocuments" isEmpty={(d) => d.length === 0}>
      {() => 'data'}
    </Load>,
  )
  expect(out).toContain(`data-state="${state}"`)
})
