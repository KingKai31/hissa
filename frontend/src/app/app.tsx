import { lazy, Suspense, useEffect, useState } from 'react'
import { ActivityRail } from '@/components/hissa/activity-rail'
import { beginStep } from '@/lib/activity'
import { LanguageSwitcher } from '@/components/hissa/language-switcher'
import { useLang } from '@/lib/lang'
import { Logo } from '@/components/hissa/logo'
import { Button } from '@/components/ui/button'
import type { LoadQuery } from '@/components/hissa/load'
import { I18nProvider, useI18n } from '@/i18n'
import { DefectsScreen } from '@/screens/defects/defects-screen'
import { DocumentsScreen } from '@/screens/documents/documents-screen'
import type { CaseDocument, Running } from '@/screens/documents/model'
import { CaseOverview } from '@/screens/overview/case-overview'
import { CaseList } from './case-list'
import { match, usePath } from './router'
import { advance, getCaseList, getOverview, getPack, recordStop } from '@/api/adapter'
import { credential } from '@/api/client'
import { Load } from '@/components/hissa/load'
import { PackScreen } from '@/screens/pack/pack-screen'
import { useLoad } from '@/api/use-load'
import { CASE, DEFECTS, DOCUMENTS, PROPOSALS } from './seed'
import { SignIn } from './sign-in'
import { useTheme } from '@/lib/theme'

const loaded = <T,>(data: T): LoadQuery<T> => ({ data, isError: false, error: null, fetchStatus: 'idle', refetch: () => {} })
// Its own chunk, so the case screens never download the 3D.
const Landing = lazy(() => import('@/landing/landing'))
const SESSION = 'hissa-demo-session'
const WAIT = 1500 // stands in for the server

/** The overview reads the live case. Moving on and ending a case call the lifecycle; a refusal is shown, not hidden. */
function LiveOverview({ id }: { id: string }) {
  const query = useLoad((signal) => getOverview(id, signal), [id])
  const [problem, setProblem] = useState<unknown>(null)
  const act = (run: () => Promise<unknown>) => {
    setProblem(null)
    const end = beginStep('activity.writing')
    run().then(() => query.refetch(), (e: unknown) => { setProblem(e); query.refetch() }).finally(end)
  }
  return (
    <>
      {problem !== null && (
        <div className="shell pt-6">
          <Load query={{ data: undefined, isError: true, error: problem, fetchStatus: 'idle', refetch: () => setProblem(null) }}>{() => null}</Load>
        </div>
      )}
      <CaseOverview
        caseId={id}
        query={query}
        onMove={() => act(() => advance(id))}
        onStop={(stop, text) => act(() => recordStop(id, stop, text))}
        onRunChecks={() => {}} // no endpoint: checks are not exposed
        onDeclareParcel={() => {}} // no endpoint: the parcel is set when the case is opened
      />
    </>
  )
}

function LiveCaseList() {
  return <CaseList query={useLoad((signal) => getCaseList(signal), [])} />
}

function LivePack({ id }: { id: string }) {
  const overview = useLoad((signal) => getOverview(id, signal), [id])
  return <PackScreen caseId={id} query={useLoad((signal) => getPack(id, signal), [id])} overview={overview.data} />
}

function Screens() {
  const route = match(usePath())
  const { t } = useI18n()
  const { theme, toggle } = useTheme()
  const [user, setUser] = useState(() => sessionStorage.getItem(SESSION))
  const [documents, setDocuments] = useState(DOCUMENTS)
  const [defects, setDefects] = useState(DEFECTS)
  const [busy, setBusy] = useState<Record<string, Running | undefined>>({})
  const [uploading, setUploading] = useState<string | null>(null)

  if (route.page === 'welcome')
    return (
      <Suspense fallback={null}>
        <Landing />
      </Suspense>
    )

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
  const known = 'id' in route && (route.id === CASE.id || route.page === 'overview' || route.page === 'pack')

  return (
    <>
      <a href="#content" className="sr-only focus:not-sr-only focus:block focus:p-3">{t('ui.skip')}</a>
      <header className="bg-surface">
        <div className="shell flex flex-wrap items-center gap-x-1 py-2 sm:gap-x-4">
          <a href="/" className="flex min-h-touch items-center gap-2 text-lg font-semibold"><Logo />{t('app')}</a>
          <nav aria-label={t('ui.navMain')} className="ml-4 hidden sm:block">
            <a href="/" className="nav-link text-sm" aria-current={route.page === 'list' ? 'page' : undefined}>{t('cases')}</a>
          </nav>
          <LanguageSwitcher className="ml-auto" />
          <span className="hidden text-sm text-text-secondary sm:inline">{user}</span>
          <Button variant="ghost" className="px-3 text-sm" aria-label={t('ui.darkTheme')} aria-pressed={theme === 'dark'} onClick={toggle}>
            {t(theme === 'dark' ? 'ui.light' : 'ui.dark')}
          </Button>
          <Button
            variant="ghost"
            className="px-3 text-sm"
            onClick={() => {
              sessionStorage.removeItem(SESSION)
              credential.clear()
              setUser(null)
            }}
          >
            {t('signOut')}
          </Button>
        </div>
        <ActivityRail />
        <p role="note" className="border-b border-border bg-notice px-4 py-1 text-center text-xs text-text-secondary">
          {t('demoBanner')}
        </p>
      </header>
      <div id="content" className="min-h-screen">
      {route.page === 'list' ? (
        <LiveCaseList />
      ) : !known || route.page === 'unbuilt' ? (
        <main className="shell py-10">
          <p data-state="empty">{t(known ? 'notBuilt' : 'notFoundPage')}</p>
          <a href="/" className="link mt-3 inline-block">{t('home')}</a>
        </main>
      ) : route.page === 'overview' ? (
        <LiveOverview key={route.id} id={route.id} />
      ) : route.page === 'pack' ? (
        <LivePack key={route.id} id={route.id} />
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
      </div>
    </>
  )
}

export function App() {
  const [lang, setLang] = useLang()
  useEffect(() => {
    document.title = 'Hissa'
  }, [])
  return (
    <I18nProvider lang={lang} setLang={setLang}>
      <Screens />
    </I18nProvider>
  )
}
