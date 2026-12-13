import { useState } from 'react'
import { I18nProvider } from '@/i18n'
import { DefectsScreen } from '@/screens/defects/defects-screen'
import type { Defect, Evidence } from '@/screens/defects/model'

// Synthetic fixtures. `?view=defects`
const row = (id: string, over: Partial<Evidence>): Evidence => ({
  id, document_type: 'KA_RTC', document_year: 2024, observation: 'PRINTS', subject: null, field: null, value: null, ...over,
})

const INITIAL: Defect[] = [
  { id: 'parcel', defect_code: 'WRONG_PARCEL', description: 'The survey number on the land record is not the one the family declared.',
    dispositions: [], evidence: [row('e1', { field: 'survey number', value: '181/2', subject: '118/2' })] },
  { id: 'member', defect_code: 'FAMILY_LIST_DIFFERENCE', description: 'A declared family member is not listed.',
    dispositions: [], evidence: [row('e2', { document_type: 'RATION_CARD', observation: 'NOT_LISTED', subject: 'Lakshmamma (synthetic)' })] },
  { id: 'signature', defect_code: 'DEATH_CERT_SIGNATURE_INVALID', description: '',
    dispositions: [{ id: 'd1', reason_code: 'RESOLVED_DOCUMENT_SUPPLIED', note: 'Synthetic note.', actor_id: 'R. Gowda' }],
    evidence: [row('e3', { document_type: 'DEATH_CERT', field: 'signature', value: 'SIGNATURE_INVALID' })] },
]

export function DefectsPreview() {
  const [defects, setDefects] = useState(INITIAL)
  return (
    <I18nProvider lang="en">
      <DefectsScreen
        query={{ data: defects, isError: false, error: null, fetchStatus: 'idle', refetch: () => {} }}
        onRecord={(id, reason_code, note) =>
          setDefects((list) => list.map((d) => (d.id === id ? { ...d, dispositions: [{ id: 'new', reason_code, note, actor_id: 'Preview operator' }] } : d)))
        }
      />
    </I18nProvider>
  )
}
