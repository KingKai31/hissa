/* The explainer page, open without signing in. */
import { PURPOSE } from '@/app/purpose'
import { RefusalNotice } from '@/components/hissa/refusal'
import { buttonVariants } from '@/components/ui/button'

const STEPS = [
  ['The record', 'A family’s land record can still carry the name of someone who has died. Names are spelt differently. The survey number may not match.'],
  ['The reading', 'Hissa reads the uploaded papers and checks them against each other. Every value it reads is a proposal until a person accepts it.'],
  ['The answer', 'What is missing or does not agree is listed. Where it cannot answer, it says so by name, with the provision.'],
]

export default function Landing() {
  return (
    <main className="shell py-12">
      <h1 className="page-title">Hissa</h1>
      <p className="mt-3 max-w-3xl text-xl">{PURPOSE}</p>
      <a href="/" className={`${buttonVariants({ variant: 'primary' })} mt-6`}>Sign in</a>
      <ol className="mt-12 grid gap-6 sm:grid-cols-3">
        {STEPS.map(([title, text]) => (
          <li key={title} className="border-t border-border pt-4">
            <h2 className="font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-text-secondary">{text}</p>
          </li>
        ))}
      </ol>
      <h2 className="card-title mt-12">What a refusal looks like</h2>
      <RefusalNotice refusal={{
        code: 'SCHEDULED_TRIBE_EXCLUDED',
        reason: 'Members of Scheduled Tribes are excluded from the Hindu Succession Act.',
        rests_on: 'Hindu Succession Act 1956 s.2(2).',
        resolving_document: 'A Central Government notification directing that the Act applies.',
      }} />
      <p className="mt-6 text-sm text-text-secondary">Demonstration: every person, document and office in it is synthetic.</p>
    </main>
  )
}
