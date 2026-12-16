import { useI18n } from '@/i18n'

/* Exactly three stacked phrases from the server; the third carries the most weight. */
export function EvidenceCard({ lines }: { lines: string[] }) {
  const weight = ['text-sm text-text-secondary', 'border-t border-border text-base', 'border-t-2 border-text-primary text-xl font-semibold']
  const { t } = useI18n()
  return (
    <section data-evidence-card aria-label={t('evidenceCard')} className="card">
      <ol>
        {lines.map((line, i) => (
          <li key={line} lang="en" className={`py-3 ${weight[Math.min(i, 2)]}`}>{line}</li>
        ))}
      </ol>
    </section>
  )
}
