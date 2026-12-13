import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { I18nProvider } from '@/i18n'
import { DefectRow } from './defects-screen'
import { EvidenceList } from './evidence'
import { REASON_MEANS } from './disposition'
import { REASONS, type Evidence } from './model'

const html = (node: React.ReactNode) => renderToStaticMarkup(<I18nProvider lang="en">{node}</I18nProvider>)
const row: Evidence = { id: 'e', document_type: 'KA_RTC', document_year: null, observation: 'PRINTS', subject: '118/2', field: 'survey number', value: '181/2' }
const sideCount = (out: string) => out.split('data-side').length - 1

it('shows both sides of a mismatch', () => {
  const out = html(<EvidenceList defect="WRONG_PARCEL" rows={[row]} />)
  expect(sideCount(out)).toBe(2)
  for (const text of ['181/2', '118/2', 'The family declared']) expect(out).toContain(text)
})

it.each(['NOT_LISTED', 'LISTED'] as const)('shows both sides for %s too', (observation) => {
  expect(sideCount(html(<EvidenceList defect="FAMILY_MEMBER_MISSING" rows={[{ ...row, observation, field: null, value: null }]} />))).toBe(2)
})

it('heads a row with words, code beneath, evidence closed', () => {
  const out = html(<DefectRow defect={{ id: 'x', defect_code: 'DEATH_CERT_SIGNATURE_INVALID', description: '', dispositions: [], evidence: [row] }} onRecord={() => {}} />)
  expect(out).toMatch(/Death certificate signature is invalid<\/span><span[^>]*text-text-tertiary[^>]*>DEATH_CERT_SIGNATURE_INVALID/)
  expect(out).toContain('aria-expanded="false"')
  expect(out).not.toContain('data-disposition')
})

it('explains all 7 reasons', () => {
  expect(Object.keys(REASON_MEANS)).toEqual([...REASONS])
})

it('never heads a row with a bare code', () => {
  const out = html(<DefectRow defect={{ id: 'x', defect_code: 'NOT_YET_WORDED', description: 'd', dispositions: [], evidence: [] }} onRecord={() => {}} />)
  expect(out).toContain('A problem found in the papers')
})
