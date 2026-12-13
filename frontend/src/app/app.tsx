import { useState } from 'react'
import { Button } from '@/components/ui/button'
import type { LoadQuery } from '@/components/hissa/load'
import { I18nProvider, useI18n } from '@/i18n'
import { DefectsScreen } from '@/screens/defects/defects-screen'
import { DocumentsScreen } from '@/screens/documents/documents-screen'
import type { CaseDocument, Running } from '@/screens/documents/model'
import { CaseOverview } from '@/screens/overview/case-overview'
import { CaseList } from './case-list'
import { match, usePath } from './router'
import { CASE, DEFECTS, DOCUMENTS, OVERVIEW, PROPOSALS } from './seed'
import { SignIn } from './sign-in'

const loaded = <T,>(data: T): LoadQuery<T> => ({ data, isError: false, error: null, fetchStatus: 'idle', refetch: () => {} })
const SESSION = 'hissa-demo-session'
const WAIT = 1500 // stands in for the server

function Screens() {
  const route = match(usePath())
  const { t } = useI18n()
  const [user, setUser] = useState(() => sessionStorage.getItem(SESSION))
  const [overview, setOverview] = useState(OVERVIEW)
  const [documents, setDocuments] = useState(DOCUMENTS)
  const [defects, setDefects] = useState(DEFECTS)
  const [busy, setBusy] = useState<Record<string, Running | undefined>>({})
  const [uploading, setUploading] = useState<string | null>(null)

  if (!user)
    return (
      <SignIn
        onSignedIn={(name) => {
          sessionStorage.setItem(SESSION, name)
          setUser(name)
        }}
      />
    )

  const run = (id: string, step: Running, change: Partial<CaseDocument>) => {
    setBusy((b) => ({ ...b, [id]: step }))
    setTimeout(() => {
      setDocuments((list) => list.map((d) => (d.id === id ? { ...d, ...change } : d)))
      setBusy((b) => ({ ...b, [id]: undefined }))
    }, WAIT)
  }
  const known = 'id' in route && route.id === CASE.id

  return (
    <>
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2">
          <a href="/" className="flex min-h-touch items-center text-lg font-semibold">{t('app')}</a>
          <nav aria-label="Breadcrumb" className="flex flex-wrap gap-x-4">
            <a href="/" className="flex min-h-touch items-center text-accent-text underline">{t('cases')}</a>
            {known && route.page !== 'overview' && (
              <a href={`/cases/${CASE.id}`} className="flex min-h-touch items-center text-accent-text underline">{CASE.name}</a>
            )}
          </nav>
          <span className="ml-auto text-sm text-text-secondary">{user}</span>
          <Button
            variant="ghost"
            onClick={() => {
              sessionStorage.removeItem(SESSION)
              setUser(null)
            }}
          >
            {t('signOut')}
          </Button>
        </div>
        <p role="note" className="bg-surface-muted px-4 py-1 text-center text-sm font-medium">{t('demoBanner')}</p>
      </header>
      {route.page === 'list' ? (
        <CaseList
          query={loaded([{ id: CASE.id, name: CASE.name, dateOfDeath: CASE.dateOfDeath, lastActivity: CASE.lastActivity, state: overview.state.state }])}
        />
      ) : !known || route.page === 'unbuilt' ? (
        <main className="mx-auto max-w-3xl p-4">
          <p data-state="empty">{known ? 'This screen is not built yet.' : t('notFoundPage')}</p>
        </main>
      ) : route.page === 'overview' ? (
        <CaseOverview
          caseId={CASE.id}
          query={loaded(overview)}
          onMove={(to) => setOverview((o) => ({ ...o, state: { ...o.state, state: to } }))}
          onStop={(stop_state, reason) =>
            setOverview((o) => ({ ...o, state: { state: stop_state, transitions: [], stop: { stop_state, reason, stopped_at: new Date().toISOString() } } }))
          }
          onRunChecks={() => {}}
          onDeclareParcel={(parcel) => setOverview((o) => ({ ...o, parcel }))}
        />
      ) : route.page === 'documents' ? (
        <DocumentsScreen
          query={loaded(documents)}
          hasDeceased
          uploading={uploading}
          busy={busy}
          onUpload={(file, type) => {
            setUploading(file.name)
            setTimeout(() => {
              setDocuments((list) => [
                { id: `upload-${list.length}`, document_type: type, filename: file.name, content_sha256: 'not computed in this demonstration',
                  verification_result: null, extraction: { status: 'NOT_RUN', proposals: [] }, tampered: false },
                ...list,
              ])
              setUploading(null)
            }, WAIT)
          }}
          onVerify={(id) => run(id, 'verify', { verification_result: 'SIGNATURE_VALID' })}
          onRead={(id) => run(id, 'read', { extraction: { status: 'COMPLETED', proposals: PROPOSALS } })}
        />
      ) : (
        <DefectsScreen
          query={loaded(defects)}
          onRecord={(id, reason_code, note) =>
            setDefects((list) => list.map((d) => (d.id === id ? { ...d, dispositions: [{ id: 'new', reason_code, note, actor_id: user }] } : d)))
          }
        />
      )}
    </>
  )
}

export function App() {
  return (
    <I18nProvider lang="en">
      <Screens />
    </I18nProvider>
  )
}
