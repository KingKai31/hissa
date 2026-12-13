import { cn } from '@/lib/cn'
import { Icon, type IconName } from './icons'

/* A pale circle of the tone with its darker shade inside. Decorative: the text beside it says it. */
const TONE = {
  accent: 'bg-accent-subtle text-accent-text',
  success: 'bg-success-subtle text-success',
  warning: 'bg-warning-subtle text-warning',
  danger: 'bg-danger-subtle text-danger',
  info: 'bg-surface-muted text-info',
  neutral: 'bg-surface-muted text-text-secondary',
} as const

export type IconTone = keyof typeof TONE

export function IconBadge({ name, tone, className }: { name: IconName; tone: IconTone; className?: string }) {
  return (
    <span aria-hidden="true" data-icon-badge className={cn('inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-pill font-normal', TONE[tone], className)}>
      <Icon name={name} className="h-4 w-4" />
    </span>
  )
}
