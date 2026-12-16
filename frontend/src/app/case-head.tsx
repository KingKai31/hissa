/* The top of every case screen: where you are, what the screen is for, and the two screens that hold
   something for a live case. */
import type { Overview } from '@/screens/overview/model'
import { verdict } from './verdict'

export function CaseHead({ caseId, page, title, purpose, data }: {
  caseId: string
  page: 'overview' | 'pack'
  title: string
  purpose: string
  data?: Overview
}) {
  const parcel = data?.parcel
  const tabs = [
    ['overview', 'Conclusion', `/cases/${caseId}`],
    ['pack', data?.blockedActions?.includes('build_pack') ? 'Pack (on hold)' : 'Pack', `/cases/${caseId}/packet`],
  ] as const
  return (
    <header>
      <a href="/" className="nav-link w-fit text-sm">← All cases</a>
      <h1 className="page-title mt-1">{title}</h1>
      <p className="purpose">{purpose}</p>
      {data && (
        <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-2 text-sm">
          {page === 'pack' && <div><dt className="label">Person who died</dt><dd className="font-medium">{data.deceasedName ?? 'Not recorded'}</dd></div>}
          <div><dt className="label">Date of death</dt><dd>{data.dateOfDeath}</dd></div>
          {parcel && <div><dt className="label">Land</dt><dd>Survey {parcel.survey}{parcel.hissa ? `, hissa ${parcel.hissa}` : ''}, {parcel.village}</dd></div>}
        </dl>
      )}
      <nav aria-label="Case screens" className="mt-4 flex gap-6 border-b border-border">
        {tabs.map(([key, name, href]) => (
          <a key={key} href={href} aria-current={page === key ? 'page' : undefined}
            className={`nav-link -mb-px border-b-2 ${page === key ? 'border-accent' : 'border-transparent'}`}>
            {name}
          </a>
        ))}
      </nav>
    </header>
  )
}

export function VerdictLine({ data }: { data: Overview }) {
  const v = verdict(data)
  return (
    <div data-verdict={v.kind}>
      <p className="max-w-3xl text-xl font-semibold sm:text-2xl">{v.headline}</p>
      <p className="mt-3 max-w-3xl text-text-secondary">
        <span className="font-semibold text-text-primary">What would change this: </span>
        {v.change}
      </p>
    </div>
  )
}
