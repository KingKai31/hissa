/* A named refusal and a suspend. The reason and the provision are the product, so both always show. */
import { useI18n, type Key } from '@/i18n'
import { plain } from './wording'
import type { Suspend } from '@/screens/overview/model'

export type RefusalInfo = {
  code: string
  reason: string
  rests_on: string | null
  /** null means no document settles this refusal: the system has nothing to point to, which is an answer. */
  resolving_document: string | null
  detail?: string | null
  correlation_id?: string | null
}

const ACTIONS: Record<string, Key> = {
  advance: 'act.advance',
  build_pack: 'act.build_pack',
  complete: 'act.complete',
  submit: 'act.submit',
  alienate: 'act.alienate',
}
export const actionWords = (codes: string[], t: (key: Key) => string) =>
  codes.map((c) => (ACTIONS[c] ? t(ACTIONS[c]) : c.replaceAll('_', ' '))).join(', ')

/* The heaviest thing on any page: a finding, not a fault. Neutral surface, one structural accent rule. */
/* Server text is English only, so it is tagged as such on a Kannada or Marathi page. `translated` is for
   the one example whose words come from our own catalogue. */
export function RefusalNotice({ refusal, translated }: { refusal: RefusalInfo; translated?: boolean }) {
  const { t } = useI18n()
  const server = translated ? undefined : 'en'
  const part = 'grid gap-1 px-5 py-4 sm:grid-cols-[11rem_1fr] sm:gap-6 sm:px-8'
  return (
    <section data-state="refusal" data-refusal={refusal.code} role="status" className="overflow-hidden rounded-card border border-border bg-surface text-left shadow-raised">
      <div aria-hidden="true" className="h-1 bg-accent" />
      <h2 className="border-b border-border px-5 py-3 text-sm font-semibold text-text-secondary sm:px-8">{t('refusal.heading')}</h2>
      <dl className="divide-y divide-border">
        <div className={part}>
          <dt className="label">{t('refusal.plain')}</dt>
          <dd>
            <p lang={server} className="text-lg font-medium sm:text-xl">{plain(refusal.reason)}</p>
            {refusal.detail && <p lang={server} className="mt-1 text-sm text-text-secondary">{plain(refusal.detail)}</p>}
          </dd>
        </div>
        <div className={part}>
          <dt className="label">{t('refusal.provision')}</dt>
          <dd data-provision lang={refusal.rests_on ? 'en' : undefined} className={refusal.rests_on ? 'font-statute text-lg' : undefined}>{refusal.rests_on ? plain(refusal.rests_on) : t('refusal.noProvision')}</dd>
        </div>
        <div className={part}>
          <dt className="label">{t('refusal.settles')}</dt>
          <dd data-resolving-document lang={refusal.resolving_document ? server : undefined}>{refusal.resolving_document ? plain(refusal.resolving_document) : t('refusal.noDocument')}</dd>
        </div>
        <div className={`${part} bg-surface-muted`}>
          <dt className="label">{t('refusal.code')}</dt>
          <dd><code className="select-all break-all font-mono text-sm">{refusal.code}</code></dd>
        </div>
      </dl>
    </section>
  )
}

/* Temporary and resumable: dashed, unraised, and says it lifts by itself. */
export function Suspended({ suspends, blocked }: { suspends: Suspend[]; blocked?: string[] }) {
  const { t } = useI18n()
  return (
    <section data-state="suspended" className="rounded-card border border-dashed border-border-strong bg-surface-muted p-5 sm:px-8">
      <h2 className="flex flex-wrap items-baseline gap-x-3 text-sm font-semibold">
        <span>{t('suspend.paused')}</span>
        <span className="font-normal text-text-secondary">{t('suspend.resumes')}</span>
      </h2>
      <ul className="mt-2 divide-y divide-border">
        {suspends.map((s) => (
          <li key={s.code} data-suspend={s.code} className="py-3">
            <p lang="en" className="text-lg">{plain(s.reason)}</p>
            {s.blocks.length > 0 && <p className="mt-1 text-sm text-text-secondary">{t('suspend.holds', { list: actionWords(s.blocks, t) })}</p>}
            <code className="code-badge mt-2">{s.code}</code>
          </li>
        ))}
      </ul>
      {blocked && blocked.length > 0 && (
        <p data-blocked={blocked.join(' ')} className={suspends.length > 1 ? 'mt-2 text-sm font-semibold' : 'sr-only'}>
          {t('suspend.until', { list: actionWords(blocked, t) })}
        </p>
      )}
    </section>
  )
}
