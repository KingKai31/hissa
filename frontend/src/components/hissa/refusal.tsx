/* A named refusal and a suspend. The reason and the provision are the product, so both always show. */
import { useI18n } from '@/i18n'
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

/* A finding, not a fault: neutral card, thin accent rule. The four parts share one size. */
export function RefusalNotice({ refusal }: { refusal: RefusalInfo }) {
  const { t } = useI18n()
  return (
    <section data-state="refusal" data-refusal={refusal.code} role="status" className="rounded-card border border-l-2 border-border border-l-accent bg-surface p-4 shadow-card sm:p-6">
      <h2 className="text-sm font-semibold text-text-secondary">{t('refusal.heading')}</h2>
      <p className="mt-3 text-base">{refusal.reason}</p>
      {refusal.detail && <p className="mt-1 text-sm text-text-secondary">{refusal.detail}</p>}
      <dl className="mt-4 divide-y divide-border border-t border-border">
        <div className="py-3">
          <dt className="text-xs text-text-secondary">{t('refusal.provision')}</dt>
          {/* The statute face and English tag are for quoted law, not for our own fallback. */}
          <dd data-provision lang={refusal.rests_on ? 'en' : undefined} className={refusal.rests_on ? 'font-statute text-base' : 'text-base'}>{refusal.rests_on ?? t('refusal.noProvision')}</dd>
        </div>
        <div className="py-3">
          <dt className="text-xs text-text-secondary">{t('refusal.settles')}</dt>
          <dd data-resolving-document className="text-base">{refusal.resolving_document ?? t('refusal.noDocument')}</dd>
        </div>
        <div className="pt-3">
          <dt className="text-xs text-text-secondary">{t('refusal.code')}</dt>
          <dd><code className="select-all break-all font-mono text-sm">{refusal.code}</code></dd>
        </div>
      </dl>
    </section>
  )
}

/* Lighter than a refusal: dashed, unfilled, provisional. */
export function Suspended({ suspends, blocked }: { suspends: Suspend[]; blocked?: string[] }) {
  const { t } = useI18n()
  return (
    <section data-state="suspended" className="rounded-card border border-dashed border-border-strong p-4 sm:p-6">
      <h2 className="text-sm font-semibold text-text-secondary">{t('suspend.heading')}</h2>
      <ul className="mt-2 divide-y divide-border">
        {suspends.map((s) => (
          <li key={s.code} data-suspend={s.code} className="py-3">
            <p>{s.reason}</p>
            {s.blocks.length > 0 && <p className="mt-1 text-sm text-text-secondary">{t('suspend.blocks', { list: s.blocks.join(', ') })}</p>}
            <p className="mt-1 text-sm text-text-secondary">{t('suspend.resumes')}</p>
            <code className="code-badge mt-2">{s.code}</code>
          </li>
        ))}
      </ul>
      {blocked && blocked.length > 0 && <p data-blocked className="mt-2 text-sm font-semibold">{t('suspend.until', { list: blocked.join(', ') })}</p>}
    </section>
  )
}
