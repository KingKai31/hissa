/* Three stacked records. Decorative: the wordmark beside it names the app. */
export function Logo() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6 shrink-0 text-text-primary">
      <rect width="24" height="24" rx="6" fill="currentColor" />
      <g className="text-surface" fill="currentColor">
        <rect x="6" y="6.5" width="12" height="2.5" rx="1" />
        <rect x="6" y="11" width="12" height="2.5" rx="1" />
        <rect x="6" y="15.5" width="7" height="2.5" rx="1" />
      </g>
    </svg>
  )
}
