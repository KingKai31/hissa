import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { DEMO } from './seed'

export function SignIn({ onSignedIn }: { onSignedIn: (username: string) => void }) {
  const { t } = useI18n()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [refused, setRefused] = useState(false)
  const attempt = (name: string, secret: string) => {
    if (name === DEMO.username && secret === DEMO.password) onSignedIn(name)
    else setRefused(true)
  }
  const field = 'mt-1 block min-h-touch w-full rounded-control border border-border-strong bg-surface px-3 text-base font-normal'
  // Spec: no autofill, suggestions or spellcheck.
  const plain = { autoComplete: 'off', autoCorrect: 'off', autoCapitalize: 'off', spellCheck: false, 'data-lpignore': 'true', 'data-1p-ignore': 'true' }
  return (
    <main className="mx-auto max-w-sm p-4 pt-16">
      <form
        autoComplete="off"
        className="rounded-card border border-border bg-surface p-6"
        onSubmit={(e) => {
          e.preventDefault()
          attempt(username, password)
        }}
      >
        <h1 className="text-2xl font-semibold">{t('signIn')}</h1>
        <label className="mt-4 block text-sm font-medium">
          {t('username')}
          <input {...plain} type="text" value={username} onChange={(e) => setUsername(e.target.value)} className={field} />
        </label>
        <label className="mt-3 block text-sm font-medium">
          {t('password')}
          <input {...plain} type="password" value={password} onChange={(e) => setPassword(e.target.value)} className={field} />
        </label>
        {refused && <p role="alert" className="mt-3 text-sm text-danger">The username or password is not right.</p>}
        <Button type="submit" variant="primary" className="mt-4 w-full">{t('signIn')}</Button>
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
    </main>
  )
}
