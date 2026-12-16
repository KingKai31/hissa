import { useState } from 'react'
import { getCaseList } from '@/api/adapter'
import { ApiError, credential } from '@/api/client'
import { Button } from '@/components/ui/button'
import { LanguageSwitcher } from '@/components/hissa/language-switcher'
import { useI18n, type Key } from '@/i18n'
import { Logo } from '@/components/hissa/logo'

const REJECTED: Key = 'signin.keyRejected'
const PROBLEMS: Record<string, Key> = {
  NOT_AUTHENTICATED: REJECTED,
  ROLE_NOT_PERMITTED: 'signin.notOperatorKey',
  RATE_LIMITED: 'signin.rateLimited',
  UNREACHABLE: 'signin.unreachable',
  API_NOT_CONFIGURED: 'signin.notConfigured',
}

/** There is no login endpoint: the key is the credential, tried on the first read. Null means accepted. */
export async function checkOperatorKey(key: string): Promise<Key | null> {
  // Anything outside printable ASCII cannot go in a header, and fetch would report it as a network fault.
  if (!/^[\x21-\x7e]+$/.test(key)) return REJECTED
  credential.set(key)
  try {
    await getCaseList()
    return null
  } catch (e) {
    credential.clear()
    return (e instanceof ApiError && PROBLEMS[e.reason]) || 'signin.checkFailed'
  }
}

export function SignIn({ onSignedIn }: { onSignedIn: (username: string) => void }) {
  const { t } = useI18n()
  const [username, setUsername] = useState('')
  const [key, setKey] = useState('')
  const [problem, setProblem] = useState<Key | null>(null)
  const [checking, setChecking] = useState(false)
  const attempt = async () => {
    const name = username.trim()
    if (!name || !key.trim()) return setProblem('signin.missingFields')
    setProblem(null)
    setChecking(true)
    const refused = await checkOperatorKey(key.trim())
    setChecking(false)
    if (refused) setProblem(refused)
    else onSignedIn(name)
  }
  // Spec: no autofill, suggestions or spellcheck.
  const plain = { autoComplete: 'off', autoCorrect: 'off', autoCapitalize: 'off', spellCheck: false, 'data-lpignore': 'true', 'data-1p-ignore': 'true' }
  return (
    <main className="shell grid min-h-screen content-center items-center gap-8 py-8 md:grid-cols-[1.2fr_1fr] md:gap-16">
      <div>
        <p className="flex items-center gap-2 text-lg font-semibold"><Logo />{t('app')}</p>
        <h1 className="mt-5 text-xl font-semibold sm:text-2xl">{t('app.purpose')}</h1>
        <p className="mt-4 text-sm"><a href="/welcome" className="link">{t('ui.how')}</a></p>
      </div>
      <div>
      <div className="mb-3 flex justify-end"><LanguageSwitcher /></div>
      <p className="mb-4 font-medium">{t('signin.product')}</p>
      <p className="mb-3 rounded-card border border-border bg-surface px-4 py-3 text-sm">
        {t('signin.judgeName')} <code className="mx-1 font-semibold">judge</code> {t('signin.judgeKey')} <code className="mx-1 font-semibold">hissa123</code>
      </p>
      <p className="mb-4 text-sm text-text-secondary">{t('signin.synthetic')}</p>
      <form
        autoComplete="off"
        className="rounded-card border border-border bg-surface p-6 shadow-raised"
        onSubmit={(e) => {
          e.preventDefault()
          if (!checking) void attempt()
        }}
      >
        <h2 className="card-title mb-5">{t('signIn')}</h2>
        <label className="field-label">
          {t('username')}
          <input {...plain} type="text" value={username} onChange={(e) => setUsername(e.target.value)} className="field" />
        </label>
        <label className="field-label mt-4">
          {t('signin.operatorKey')}
          {/* type=password only to mask it on screen */}
          <input {...plain} type="password" value={key} onChange={(e) => setKey(e.target.value)} className="field" />
        </label>
        {problem && <p role="alert" className="mt-3 text-sm text-danger">{t(problem)}</p>}
        <Button type="submit" variant="primary" className="mt-6 w-full" disabled={checking}>{t('signIn')}</Button>
      </form>
      </div>
    </main>
  )
}
