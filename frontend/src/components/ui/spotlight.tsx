/* Adapted from Magic UI "magic-card" (MIT), gradient mode. It is a layer inside a card rather than a
   wrapper, so a card stays the section, article or link it was. The card must be position: relative. */
import { motion, useMotionTemplate, useMotionValue } from 'motion/react'
import { useEffect, useRef } from 'react'

const SIZE = 240

export function Spotlight() {
  const ref = useRef<HTMLSpanElement>(null)
  const x = useMotionValue(-SIZE)
  const y = useMotionValue(-SIZE)
  useEffect(() => {
    const card = ref.current?.parentElement
    if (!card) return
    const move = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return
      const rect = card.getBoundingClientRect()
      x.set(e.clientX - rect.left)
      y.set(e.clientY - rect.top)
    }
    const leave = () => {
      x.set(-SIZE)
      y.set(-SIZE)
    }
    card.addEventListener('pointermove', move)
    card.addEventListener('pointerleave', leave)
    return () => {
      card.removeEventListener('pointermove', move)
      card.removeEventListener('pointerleave', leave)
    }
  }, [x, y])
  const background = useMotionTemplate`radial-gradient(${SIZE}px circle at ${x}px ${y}px, hsl(var(--color-accent) / 0.07), transparent 100%)`
  return <motion.span ref={ref} aria-hidden="true" data-spotlight className="pointer-events-none absolute inset-0 rounded-[inherit]" style={{ background }} />
}
