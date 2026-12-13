import { useI18n } from '@/i18n'
import type { Evidence } from './model'

export type Side = { source: string; says: string; value: string }

/** The two things that disagree, or the one observation where nothing is compared. */
export function sides(defect: string, row: Evidence, words: {
  t: (key: 'evidence.PRINTS' | 'evidence.LISTED' | 'evidence.NOT_LISTED_FIELD' | 'evidence.NOT_LISTED_PERSON' | 'evidence.DECLARED' | 'evidence.NO_MATCH' | 'evidence.SIGNATURE' | 'evidence.NO_DOCUMENT') => string
  code: (key: string) => string
}): Side[] {
  const { t, code } = words
  const field = (name: string) => code(`field.${name.replace(/ /g, '_')}`).replace(/^field\./, '')
  const source = row.document_type
    ? `${code(row.document_type)}${row.document_year ? ` (${row.document_year})` : ''}`
    : t('evidence.NO_DOCUMENT')
  const subject = row.subject ?? '—'
  if (row.observation === 'RECORD') return [{ source, says: 'Records', value: subject }]
  if (row.field === 'signature') return [{ source, says: t('evidence.SIGNATURE'), value: code(row.value ?? '') }]
  if (row.observation === 'PRINTS') {
    const printed = { source, says: `${t('evidence.PRINTS')} · ${field(row.field ?? '')}`, value: row.value ?? '—' }
    if (!row.subject) return [printed]
    const family = defect === 'WRONG_PARCEL'
    return [printed, { source: family ? 'The family' : 'People on record', says: t(family ? 'evidence.DECLARED' : 'evidence.NO_MATCH'), value: row.subject }]
  }
  if (row.observation === 'LISTED')
    return [
      { source, says: t('evidence.LISTED'), value: subject },
      { source: 'The family', says: t('evidence.DECLARED'), value: `${subject} was not declared` },
    ]
  const missingField = defect === 'MISSING_FIELD'
  const value = missingField ? field(subject) : subject
  return [
    { source, says: t(missingField ? 'evidence.NOT_LISTED_FIELD' : 'evidence.NOT_LISTED_PERSON'), value },
    { source: missingField ? 'What the check needs' : 'The family', says: missingField ? 'Needed on this record' : t('evidence.DECLARED'), value },
  ]
}

/* Both sides are always rendered: stacked on a phone, next to each other when there is room.
   Two RECORD rows are the two sides of a possible match, so rows are laid out the same way. */
export function EvidenceList({ defect, rows }: { defect: string; rows: Evidence[] }) {
  const { t, code } = useI18n()
  const pairs = rows.every((r) => r.observation === 'RECORD')
    ? [{ id: 'records', sides: rows.flatMap((r) => sides(defect, r, { t, code })) }]
    : rows.map((r) => ({ id: r.id, sides: sides(defect, r, { t, code }) }))
  return (
    <div>
      <h3 className="text-sm font-semibold">{t('evidenceHeading')}</h3>
      <ul className="mt-4 flex flex-col gap-4">
        {pairs.map((pair) => (
          <li key={pair.id} data-pair className="flex flex-col gap-2 sm:flex-row">
            {pair.sides.map((side, i) => (
              <div key={i} data-side className="min-w-0 flex-1 rounded-card border border-border-strong bg-bg p-3">
                <p className="text-xs font-semibold uppercase text-text-secondary">
                  {pair.sides.length > 1 ? `Side ${i + 1} · ` : ''}{side.source}
                </p>
                <p className="mt-2 text-sm text-text-secondary">{side.says}</p>
                <p className="mt-2 break-words text-lg font-semibold">{side.value}</p>
              </div>
            ))}
          </li>
        ))}
      </ul>
    </div>
  )
}
