import { expect, it } from 'vitest'
import { match } from './router'
import { DEFECTS, DOCUMENTS, OVERVIEW } from './seed'

it('matches the routes of the path', () => {
  expect(match('/').page).toBe('list')
  expect(match('/welcome').page).toBe('welcome')
  expect(match('/cases/c1')).toEqual({ page: 'overview', id: 'c1' })
  expect(match('/cases/c1/documents').page).toBe('documents')
  expect(match('/cases/c1/defects').page).toBe('defects')
  expect(match('/cases/c1/ledger').page).toBe('unbuilt')
  expect(match('/cases/new').page).toBe('notFound')
  expect(match('/nope').page).toBe('notFound')
})

it('the seeded case tells one story', () => {
  const [side] = DEFECTS[0].evidence
  const survey = DOCUMENTS[0].extraction.proposals.find((p) => p.field === 'survey_number')!
  expect(side.value).toBe(survey.value)
  expect(side.subject).toBe(OVERVIEW.parcel!.survey)
  expect(DEFECTS.filter((d) => d.dispositions.length === 0)).toHaveLength(1)
})
