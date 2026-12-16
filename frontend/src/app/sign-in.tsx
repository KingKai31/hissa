import { useState } from 'react'
import { getCaseList } from '@/api/adapter'
import { ApiError, credential } from '@/api/client'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'

const REJECTED = 'Operator key rejected. Check that the whole key was pasted and has not been revoked.'
const PROBLEMS: Record<string, string> = {
  NOT_AUTHENTICATED: REJECTED,
  ROLE_NOT_PERMITTED: 'This key is not an operator key.',
  RATE_LIMITED: 'Too many requests with this key. Wait a minute and try again.',
  UNREACHABLE: 'The server cannot be reached. The key was not checked.',
  API_NOT_CONFIGURED: 'This site has no server address configured. The key was not checked.',
}

/** There is no login endpoint: the key is the credential, tried on the first read. Null means accepted. */
export async function checkOperatorKey(key: string): Promise<string | null> {
  // Anything outside printable ASCII cannot go in a header, and fetch would report it as a network fault.
  if (!/^[\x21-\x7e]+$/.test(key)) return REJECTED
  credential.set(key)
  try {
    await getCaseList()
    return null
  } catch (e) {
    credential.clear()
    return (e instanceof ApiError && PROBLEMS[e.reason]) || 'The server could not check the key. Try again.'
  }
}

export function SignIn({ onSignedIn }: { onSignedIn: (username: string) => void }) {
  const { t } = useI18n()
  const [username, setUsername] = useState('')
  const [key, setKey] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const [checking, setChecking] = useState(false)
  const attempt = async () => {
    const name = username.trim()
    if (!name || !key.trim()) return setProblem('Enter a username and an operator key.')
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
          Operator key
          {/* type=password only to mask it on screen */}
          <input {...plain} type="password" value={key} onChange={(e) => setKey(e.target.value)} className="field" />
        </label>
        {problem && <p role="alert" className="mt-3 text-sm text-danger">{problem}</p>}
        <Button type="submit" variant="primary" className="mt-6 w-full" disabled={checking}>{t('signIn')}</Button>
      </form>
      <p className="mt-4 text-center text-sm">
        <a href="/welcome" className="link">How Hissa works</a>
      </p>
    </main>
    </div>
  )
}
