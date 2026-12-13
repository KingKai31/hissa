/* Three rising bars, for shares. Decorative: the wordmark beside it names the app. */
export function Logo() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-8 w-8 shrink-0 text-accent">
      <rect width="24" height="24" rx="7" fill="currentColor" />
      <g className="text-accent-contrast" fill="currentColor">
        <rect x="6" y="12" width="3" height="6" rx="1.5" />
        <rect x="10.5" y="9" width="3" height="9" rx="1.5" />
        <rect x="15" y="6" width="3" height="12" rx="1.5" />
      </g>
    </svg>
  )
}
