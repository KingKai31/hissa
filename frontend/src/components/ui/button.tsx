/* Ripple adapted from Magic UI "ripple-button" (MIT), with our variants, colours and radius. */
import { cva, type VariantProps } from 'class-variance-authority'
import { useState, type ComponentPropsWithRef, type MouseEvent } from 'react'
import { Icon } from '@/components/hissa/icons'
import { cn } from '@/lib/cn'

export const buttonVariants = cva(
  'relative isolate inline-flex min-h-touch items-center justify-center gap-2 overflow-hidden rounded-control px-5 py-2.5 font-medium transition-[transform,background-color] duration-150 enabled:active:scale-[0.98] motion-reduce:transition-none motion-reduce:active:scale-100 disabled:cursor-not-allowed disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-accent pl-6 pr-12 text-accent-contrast shadow-button enabled:hover:bg-accent-hover',
        secondary: 'border border-border bg-surface text-text-primary enabled:hover:bg-surface-muted',
        ghost: 'text-text-primary enabled:hover:bg-surface-muted',
      },
    },
    defaultVariants: { variant: 'secondary' },
  },
)

/** The white circle on the right edge of a primary button. */
export function ArrowChip() {
  return (
    <span aria-hidden="true" className="absolute right-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-pill bg-accent-contrast text-accent">
      <Icon name="arrow" className="h-4 w-4" />
    </span>
  )
}

type ButtonProps = ComponentPropsWithRef<'button'> & VariantProps<typeof buttonVariants>
type Ripple = { key: number; x: number; y: number; size: number }

export function Button({ className, variant, type = 'button', onClick, children, ...props }: ButtonProps) {
  const [ripples, setRipples] = useState<Ripple[]>([])
  const press = (event: MouseEvent<HTMLButtonElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    const size = Math.max(rect.width, rect.height)
    // A keyboard press has no pointer position: ripple from the centre.
    const x = (event.detail ? event.clientX - rect.left : rect.width / 2) - size / 2
    const y = (event.detail ? event.clientY - rect.top : rect.height / 2) - size / 2
    setRipples((list) => [...list, { key: (list.at(-1)?.key ?? 0) + 1, x, y, size }])
    onClick?.(event)
  }
  return (
    <button type={type} className={cn(buttonVariants({ variant }), className)} onClick={press} {...props}>
      {children}
      {variant === 'primary' && <ArrowChip />}
      {ripples.map((r) => (
        <span
          key={r.key}
          aria-hidden="true"
          onAnimationEnd={() => setRipples((list) => list.filter((other) => other.key !== r.key))}
          className="pointer-events-none absolute -z-10 animate-rippling rounded-[50%] bg-current opacity-30 motion-reduce:hidden"
          style={{ width: r.size, height: r.size, left: r.x, top: r.y }}
        />
      ))}
    </button>
  )
}
