/* Exactly three stacked phrases from the server; the third carries the most weight. */
export function EvidenceCard({ lines }: { lines: string[] }) {
  const weight = ['text-sm text-text-secondary', 'border-t border-border text-base', 'border-t-2 border-text-primary text-xl font-semibold']
  return (
    <section data-evidence-card aria-label="What the file shows" className="card">
      <ol>
        {lines.map((line, i) => (
          <li key={line} className={`py-3 ${weight[Math.min(i, 2)]}`}>{line}</li>
        ))}
      </ol>
    </section>
  )
}
