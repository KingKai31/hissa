import { useState } from 'react'
import { I18nProvider } from '@/i18n'
import { DocumentsScreen } from '@/screens/documents/documents-screen'
import type { CaseDocument, Proposal, Running, SignatureResult } from '@/screens/documents/model'

// Synthetic fixtures; the calls are timers. `?view=documents&delay=ms`
const delay = Number(new URLSearchParams(location.search).get('delay') ?? 1500)

const PROPOSALS: Proposal[] = [
  { event_id: 'p1', field: 'survey_number', value: '181/2', source_span: { page: 1, text: 'Sy. No. 181/2' } },
  { event_id: 'p2', field: 'village', value: 'Halli', source_span: { page: 1, text: 'Village: Halli' } },
  { event_id: 'p3', field: 'extent', value: '2-14', source_span: { page: 2, text: 'Extent 2-14' } },
]

const doc = (id: string, verification_result: SignatureResult | null, over: Partial<CaseDocument> = {}): CaseDocument => ({
  id,
  document_type: 'KA_RTC',
  filename: `${id}.pdf`,
  content_sha256: '3fa2c91b7d04e6a18c55b0f2d9e47a6013bb8c2e5f9a1d4470e2c6b8a5d1f093',
  verification_result,
  extraction: { status: 'NOT_RUN', proposals: [] },
  tampered: false,
  ...over,
})

const INITIAL: CaseDocument[] = [
  doc('new-record', null),
  doc('valid', 'SIGNATURE_VALID', { extraction: { status: 'COMPLETED', proposals: PROPOSALS.slice(0, 2) } }),
  doc('invalid', 'SIGNATURE_INVALID', { document_type: 'DEATH_CERT' }),
  doc('unverified', 'SIGNATURE_UNVERIFIED'),
  doc('unsigned', 'NO_SIGNATURE_PRESENT', { document_type: 'RATION_CARD', extraction: { status: 'TIMED_OUT', proposals: [] } }),
  doc('changed', 'SIGNATURE_VALID', { tampered: true }),
]

export function DocumentsPreview() {
  const [documents, setDocuments] = useState(INITIAL)
  const [busy, setBusy] = useState<Record<string, Running | undefined>>({})
  const [uploading, setUploading] = useState<string | null>(null)

  const run = (id: string, step: Running, change: Partial<CaseDocument>) => {
    setBusy((b) => ({ ...b, [id]: step }))
    setTimeout(() => {
      setDocuments((list) => list.map((d) => (d.id === id ? { ...d, ...change } : d)))
      setBusy((b) => ({ ...b, [id]: undefined }))
    }, delay)
  }

  return (
    <I18nProvider lang="en">
      <DocumentsScreen
        query={{ data: documents, isError: false, error: null, fetchStatus: 'idle', refetch: () => {} }}
        hasDeceased
        uploading={uploading}
        busy={busy}
        onUpload={(file, type) => {
          setUploading(file.name)
          setTimeout(() => {
            setDocuments((list) => [doc(`upload-${list.length}`, null, { document_type: type, filename: file.name }), ...list])
            setUploading(null)
          }, delay)
        }}
        onVerify={(id) => run(id, 'verify', { verification_result: 'SIGNATURE_VALID' })}
        onRead={(id) => run(id, 'read', { extraction: { status: 'COMPLETED', proposals: PROPOSALS } })}
        onOpen={() => {}}
      />
    </I18nProvider>
  )
}
