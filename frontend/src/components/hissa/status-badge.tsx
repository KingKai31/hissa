import { cva, type VariantProps } from 'class-variance-authority'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'

const badge = cva('inline-block rounded-badge border px-2 py-1 text-xs font-medium', {
  variants: {
    tone: {
      neutral: 'border-border-strong bg-surface-muted text-text-primary',
      accent: 'border-accent bg-accent-subtle text-accent-text',
      success: 'border-success bg-success-subtle text-success',
      warning: 'border-warning bg-warning-subtle text-warning',
      danger: 'border-danger bg-surface text-danger',
      info: 'border-info bg-surface-muted text-info',
      done: 'border-success bg-success-subtle text-text-primary',
      pending: 'border-border bg-transparent text-text-tertiary',
    },
  },
  defaultVariants: { tone: 'neutral' },
})

/** Workflow states, stop states, evidence tiers: translated label, machine code beneath. */
export function StatusBadge({ value, tone, className, lead }: { value: string; className?: string; lead?: React.ReactNode } & VariantProps<typeof badge>) {
  const { code } = useI18n()
  const label = code(value)
  return (
    <span className={cn(badge({ tone }), className)}>
      {lead}
      <span className="min-w-0">
        <span className="block">{label}</span>
        {/* Only a machine code is repeated; a phrase with a space is not one. */}
        {label !== value && !value.includes(' ') && <small className="block break-all font-normal" style={{ fontSize: 11 }}>{value}</small>}
      </span>
    </span>
  )
}
