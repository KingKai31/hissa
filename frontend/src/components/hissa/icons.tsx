// Inline so no icon dependency. All decorative: the adjacent text carries the meaning.
const PATHS = {
  check: 'M5 13l4 4L19 7',
  proposed: 'M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2M12 18h.01',
  refresh: 'M20 11a8 8 0 0 0-14-4L4 9m0-5v5h5M4 13a8 8 0 0 0 14 4l2-2m0 5v-5h-5',
  dash: 'M6 12h12',
  arrow: 'M5 12h14m-6-6l6 6-6 6',
  doc: 'M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 11v5M12 8h.01',
  cross: 'M6 6l12 12M18 6L6 18',
  upload: 'M12 16V5m-5 5l5-5 5 5M5 19h14',
  seal: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM13 7l-3 5h4l-3 5',
  alert: 'M12 4v11M12 20h.01',
  lock: 'M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3',
}

export type IconName = keyof typeof PATHS

export function Icon({ name, className = 'mt-1 h-4 w-4 shrink-0' }: { name: IconName; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}
