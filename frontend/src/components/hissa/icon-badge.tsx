import { cn } from '@/lib/cn'
import { Icon, type IconName } from './icons'

/* A pale circle of the tone with a saturated shade of it inside. Decorative: the text beside it says it. */
const TONE = {
  accent: 'bg-icon-accent-bg text-icon-accent',
  success: 'bg-icon-success-bg text-icon-success',
  warning: 'bg-icon-warning-bg text-icon-warning',
  danger: 'bg-icon-danger-bg text-icon-danger',
  info: 'bg-icon-info-bg text-icon-info',
  neutral: 'bg-icon-neutral-bg text-icon-neutral',
} as const

export type IconTone = keyof typeof TONE

export function IconBadge({ name, tone, className }: { name: IconName; tone: IconTone; className?: string }) {
  return (
    <span aria-hidden="true" data-icon-badge className={cn('inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-pill font-normal', TONE[tone], className)}>
      <Icon name={name} className="h-4 w-4" />
    </span>
  )
}
