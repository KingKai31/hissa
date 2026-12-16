/* The explainer page, open without signing in. */
import { buttonVariants } from '@/components/ui/button'

const STEPS = [
  ['The record', 'A family’s land record can still carry the name of someone who has died. Names are spelt differently. The survey number may not match.'],
  ['The reading', 'Hissa reads the uploaded papers and checks them against each other. Every value it reads is a proposal until a person accepts it.'],
  ['The next step', 'What is missing or does not agree is listed, with the papers behind it, so the family knows what to take to which office.'],
]

export default function Landing() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-10">
      <h1 className="page-title">Hissa</h1>
      <p className="mt-2 text-lg">Preparing Indian land-record cases, one paper at a time.</p>
      <ol className="mt-8 border-t border-border">
        {STEPS.map(([title, text]) => (
          <li key={title} className="border-b border-border py-4">
            <h2 className="card-title">{title}</h2>
            <p className="text-text-secondary">{text}</p>
          </li>
        ))}
      </ol>
      <a href="/" className={`${buttonVariants({ variant: 'primary' })} mt-8`}>Sign in</a>
      <p className="mt-4 text-sm text-text-secondary">Demonstration: every person, document and office in it is synthetic.</p>
    </main>
  )
}
