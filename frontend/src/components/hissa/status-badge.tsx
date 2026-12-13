import { cva, type VariantProps } from 'class-variance-authority'
import { useI18n } from '@/i18n'

const badge = cva('inline-block rounded-badge border px-2 py-1 text-sm font-medium', {
  variants: {
    tone: {
      neutral: 'border-border-strong bg-surface text-text-primary',
      accent: 'border-accent bg-accent-subtle text-accent',
      success: 'border-success bg-surface text-success',
      warning: 'border-warning bg-warning-subtle text-warning',
      danger: 'border-danger bg-surface text-danger',
      info: 'border-info bg-surface text-info',
    },
  },
  defaultVariants: { tone: 'neutral' },
})

/** Workflow states, stop states, evidence tiers: translated label, machine code beneath. */
export function StatusBadge({ value, tone }: { value: string } & VariantProps<typeof badge>) {
  const { code } = useI18n()
  const label = code(value)
  return (
    <span className={badge({ tone })}>
      {label}
      {label !== value && <small className="block break-all text-xs font-normal">{value}</small>}
    </span>
  )
}
