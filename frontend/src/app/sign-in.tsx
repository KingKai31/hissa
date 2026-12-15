import { Spotlight } from '@/components/ui/spotlight'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { DEMO } from './seed'


export function SignIn({ onSignedIn }: { onSignedIn: (username: string, secret: string) => void }) {
  const { t } = useI18n()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [refused, setRefused] = useState(false)
  const attempt = (name: string, secret: string) => {
    // No login endpoint yet: the secret is the operator key. The server accepts or refuses it on the first read.
    if (name.trim() && secret) onSignedIn(name.trim(), secret)
    else setRefused(true)
  }
  // Spec: no autofill, suggestions or spellcheck.
  const plain = { autoComplete: 'off', autoCorrect: 'off', autoCapitalize: 'off', spellCheck: false, 'data-lpignore': 'true', 'data-1p-ignore': 'true' }
  return (
    <div className="wash min-h-screen">
    <main className="mx-auto max-w-sm p-4 pt-16">
      <form
        autoComplete="off"
        className="card"
        onSubmit={(e) => {
          e.preventDefault()
          attempt(username, password)
        }}
      ><Spotlight />
        <h1 className="page-title mb-8">{t('signIn')}</h1>
        <label className="field-label">
          {t('username')}
          <input {...plain} type="text" value={username} onChange={(e) => setUsername(e.target.value)} className="field" />
        </label>
        <label className="field-label mt-4">
          {t('password')}
          <input {...plain} type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="field" />
        </label>
        {refused && <p role="alert" className="mt-3 text-sm text-danger">The username or password is not right.</p>}
        <Button type="submit" variant="primary" className="mt-6 w-full">{t('signIn')}</Button>
        <Button
          className="mt-3 w-full"
          onClick={() => {
            setUsername(DEMO.username)
            setPassword(DEMO.password)
            attempt(DEMO.username, DEMO.password)
          }}
        >
          Sign in as demo
        </Button>
      </form>
      <p className="mt-4 text-center text-sm">
        <a href="/welcome" className="link">How Hissa works</a>
      </p>
    </main>
    </div>
  )
}
