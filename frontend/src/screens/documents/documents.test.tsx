import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { I18nProvider } from '@/i18n'
import type { CaseDocument } from './model'
import { steps } from './pipeline'
import { SIGNATURE_STYLE } from './signature-result'
import { DocumentsScreen } from './documents-screen'

const doc: CaseDocument = {
  id: 'd', document_type: 'KA_RTC', filename: 'a.pdf', content_sha256: 'abcdef0123', verification_result: null,
  extraction: { status: 'NOT_RUN', proposals: [] }, tampered: false,
}
const states = (over: Partial<CaseDocument>, running: 'verify' | 'read' | null = null) =>
  steps({ ...doc, ...over }, running).map((s) => s.state)

it('lights the steps in order', () => {
  expect(states({})).toEqual(['done', 'ready', 'waiting'])
  expect(states({}, 'verify')).toEqual(['done', 'running', 'waiting'])
  expect(states({ verification_result: 'SIGNATURE_VALID' }, 'read')).toEqual(['done', 'done', 'running'])
  expect(states({ verification_result: 'SIGNATURE_VALID', extraction: { status: 'COMPLETED', proposals: [] } })).toEqual(['done', 'done', 'done'])
})

it('never shows a failed signature or a failed reading as done', () => {
  expect(states({ verification_result: 'SIGNATURE_UNVERIFIED', extraction: { status: 'TIMED_OUT', proposals: [] } })).toEqual(['done', 'attention', 'attention'])
})

it('gives each signature result its own colour, border and icon', () => {
  const all = Object.values(SIGNATURE_STYLE)
  for (const key of ['box', 'tone', 'icon', 'means'] as const) expect(new Set(all.map((s) => s[key])).size, key).toBe(4)
})

it('holds a tampered file back: no checking, reading or values', () => {
  const tampered = { ...doc, tampered: true, verification_result: 'SIGNATURE_VALID' as const }
  const noop = () => {}
  const out = renderToStaticMarkup(
    <I18nProvider lang="en">
      <DocumentsScreen query={{ data: [tampered], isError: false, error: null, fetchStatus: 'idle', refetch: noop }}
        hasDeceased uploading={null} busy={{}} onUpload={noop} onVerify={noop} onRead={noop} onOpen={noop} />
    </I18nProvider>,
  )
  expect(states(tampered)).toEqual(['held', 'held', 'held'])
  expect(out).toContain('data-tamper')
  for (const absent of ['data-signature', 'Verify signature</button>', 'Read values from document</button>']) expect(out).not.toContain(absent)
})

it.each([
  ['SIGNATURE_VALID', true],
  ['SIGNATURE_UNVERIFIED', true],
  ['NO_SIGNATURE_PRESENT', true],
  ['SIGNATURE_INVALID', false],
] as const)('%s can be read: %s', (verification_result, readable) => {
  const noop = () => {}
  const out = renderToStaticMarkup(
    <I18nProvider lang="en">
      <DocumentsScreen query={{ data: [{ ...doc, verification_result }], isError: false, error: null, fetchStatus: 'idle', refetch: noop }}
        hasDeceased uploading={null} busy={{}} onUpload={noop} onVerify={noop} onRead={noop} onOpen={noop} />
    </I18nProvider>,
  )
  expect(out.includes('Read values from document</button>')).toBe(readable)
  expect(out.includes('Blocked: the signature is invalid')).toBe(!readable)
})
