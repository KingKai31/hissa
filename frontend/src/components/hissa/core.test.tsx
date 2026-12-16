import { renderToStaticMarkup as html } from 'react-dom/server'
import { expect, it } from 'vitest'
import { beginStep, useActivity } from '@/lib/activity'
import { ActivityRail } from './activity-rail'
import { EPISTEMIC, EpistemicBadge } from './epistemic-badge'
import { en } from '@/i18n/en'
import { EvidenceCard } from './evidence-card'
import { RefusalNotice } from './refusal'

it('a refusal shows all four parts, and says so when no document is named', () => {
  const out = html(<RefusalNotice refusal={{ code: 'X_CODE', reason: 'Because.', rests_on: 'S. 1', resolving_document: null }} />)
  for (const text of ['Because.', 'S. 1', en['refusal.noDocument'], 'X_CODE']) expect(out).toContain(text)
  expect(out).not.toMatch(/danger|data-icon-badge/)
})

it('the evidence card stacks three lines with the third heaviest', () => {
  const items = html(<EvidenceCard lines={['a', 'b', 'c']} />).match(/<li[^>]*>/g)!
  expect(items).toHaveLength(3)
  expect(items[2]).toContain('font-semibold')
})

it('each epistemic state has its own glyph', () => {
  const glyphs = EPISTEMIC.map((s) => html(<EpistemicBadge state={s} />).match(/<svg[^>]*>(.*)<\/svg>/)![1])
  expect(new Set(glyphs).size).toBe(5)
})

it('the rail is idle until work starts and idle again when it ends', () => {
  const Probe = () => <>{useActivity().active.length}</>
  expect(html(<ActivityRail />)).toContain('data-activity-rail="idle"')
  const end = beginStep('activity.reading')
  end()
  end()
  expect(html(<Probe />)).toBe('0')
})
