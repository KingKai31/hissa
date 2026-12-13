/* Adapted from Magic UI "blur-fade" (MIT): enter-only, no in-view or direction options. */
import { motion } from 'motion/react'

export function BlurFade({ children, className, delay = 0 }: { children: React.ReactNode; className?: string; delay?: number }) {
  return (
    <motion.div
      className={className}
      initial={{ y: 8, opacity: 0, filter: 'blur(6px)' }}
      animate={{ y: 0, opacity: 1, filter: 'blur(0px)' }}
      transition={{ delay: 0.04 + delay, duration: 0.6, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  )
}
