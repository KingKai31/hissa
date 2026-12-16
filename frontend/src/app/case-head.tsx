/* The top of every case screen: where you are, what the screen is for, and the two screens that hold
   something for a live case. */
import { actionWords } from '@/components/hissa/refusal'
import { useI18n } from '@/i18n'
import type { Overview } from '@/screens/overview/model'
import { verdict } from './verdict'

export function CaseHead({ caseId, page, title, purpose, data }: {
  caseId: string
  page: 'overview' | 'pack'
  title: string
  purpose: string
  data?: Overview
}) {
  const { t } = useI18n()
  const parcel = data?.parcel
  // The adapter words an unknown date and a range in English; they are reworded here, on the way out.
  const date = (value: string) => {
    const [a, b] = value.split(' to ')
    return b ? t('dateRange', { a, b }) : value === 'not recorded' ? t('notRecorded') : value
  }
  const tabs = [
    ['overview', t('head.conclusion'), `/cases/${caseId}`],
    ['pack', t(data?.blockedActions?.includes('build_pack') ? 'head.packHeld' : 'pack.title'), `/cases/${caseId}/packet`],
  ] as const
  return (
    <header>
      <a href="/" className="nav-link w-fit text-sm">{t('head.allCases')}</a>
      <h1 className="page-title mt-1">{title}</h1>
      <p className="purpose">{purpose}</p>
      {data && (
        <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-2 text-sm">
          {page === 'pack' && <div><dt className="label">{t('head.deceased')}</dt><dd className="font-medium">{data.deceasedName ?? t('notRecorded')}</dd></div>}
          <div><dt className="label">{t('head.death')}</dt><dd>{date(data.dateOfDeath)}</dd></div>
          {parcel && <div><dt className="label">{t('head.land')}</dt><dd>{t(parcel.hissa ? 'head.surveyHissa' : 'head.survey', { survey: parcel.survey, hissa: parcel.hissa ?? '', village: parcel.village })}</dd></div>}
        </dl>
      )}
      <nav aria-label={t('nav.screens')} className="mt-4 flex gap-6 border-b border-border">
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
  const { t, code } = useI18n()
  const v = verdict(data)
  return (
    <div data-verdict={v.kind}>
      <p className="max-w-3xl text-xl font-semibold sm:text-2xl">{t(v.headline, v.blocks && { list: actionWords(v.blocks, t), stage: code(data.state.state) })}</p>
      <p className="mt-3 max-w-3xl text-text-secondary">
        <span className="font-semibold text-text-primary">{t('verdict.change')} </span>
        {v.change && `${t(v.change)} `}
        {v.server && <span lang="en">{v.server}</span>}
      </p>
    </div>
  )
}
