import { cva, type VariantProps } from 'class-variance-authority'
import type { ComponentPropsWithRef } from 'react'
import { cn } from '@/lib/cn'

export const buttonVariants = cva(
  'inline-flex min-h-touch items-center justify-center gap-2 rounded-control px-5 py-2.5 font-medium disabled:cursor-not-allowed disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-accent text-accent-contrast shadow-button enabled:hover:bg-accent-hover',
        secondary: 'border border-border-strong bg-surface text-text-primary enabled:hover:bg-surface-muted',
        ghost: 'text-text-primary enabled:hover:bg-surface-muted',
      },
    },
    defaultVariants: { variant: 'secondary' },
  },
)

type ButtonProps = ComponentPropsWithRef<'button'> & VariantProps<typeof buttonVariants>

export function Button({ className, variant, type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={cn(buttonVariants({ variant }), className)} {...props} />
}
