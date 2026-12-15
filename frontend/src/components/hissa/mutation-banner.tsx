type Banner = { title: string; body: string; quotes: { source: string; text: string }[] }

export function MutationBanner({ banner }: { banner: Banner }) {
  return (
    <section data-mutation-banner className="rounded-card border border-l-2 border-border border-l-accent bg-surface p-4 shadow-card sm:p-6">
      <h2 className="card-title">{banner.title}</h2>
      <p>{banner.body}</p>
      {banner.quotes.map((q) => (
        <figure key={q.source} className="mt-5 border-t border-border pt-4">
          <blockquote lang="en" className="font-statute text-lg">
            <q>{q.text}</q>
          </blockquote>
          <figcaption className="mt-2 font-statute text-sm text-text-secondary">{q.source}</figcaption>
        </figure>
      ))}
    </section>
  )
}
