import { motion, useReducedMotion } from 'motion/react'
import { forwardRef, type ComponentPropsWithoutRef } from 'react'

/**
 * Entrance for pages, sections and popups. Reduced-motion users get the fade without movement.
 * forwardRef is required on React 18: Base UI's `render` prop needs the DOM node to manage focus.
 */
export const FadeUp = forwardRef<HTMLDivElement, ComponentPropsWithoutRef<typeof motion.div>>(
  function FadeUp({ transition, ...props }, ref) {
    const reduce = useReducedMotion()
    return (
      <motion.div
        ref={ref}
        initial={{ opacity: 0, y: reduce ? 0 : 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, ease: 'easeOut', ...transition }}
        {...props}
      />
    )
  },
)
