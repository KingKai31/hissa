import { useState } from 'react'
import { getCaseList } from '@/api/adapter'
import { ApiError, credential } from '@/api/client'
import { Button } from '@/components/ui/button'
import { LanguageSwitcher } from '@/components/hissa/language-switcher'
import { useI18n, type Key } from '@/i18n'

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
    <div className="min-h-screen">
    <main className="mx-auto max-w-sm p-4 pt-16">
      <div className="mb-4 flex justify-end"><LanguageSwitcher /></div>
      <form
        autoComplete="off"
        className="card"
        onSubmit={(e) => {
          e.preventDefault()
          if (!checking) void attempt()
        }}
      >
        <h1 className="page-title mb-8">{t('signIn')}</h1>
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
      <p className="mt-4 text-center text-sm">
        <a href="/welcome" className="link">{t('signIn.how')}</a>
      </p>
    </main>
    </div>
  )
}
