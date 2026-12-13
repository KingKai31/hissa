/* The explainer page, open without signing in. The only screen with 3D: nobody fills a form here. */
import { MotionConfig } from 'motion/react'
import { BlurFade } from '@/components/ui/blur-fade'
import { ArrowChip, buttonVariants } from '@/components/ui/button'
import Hero3DBackground from './hero-3d'

const STEPS = [
  ['The record', 'A family’s land record can still carry the name of someone who has died. Names are spelt differently. The survey number may not match.'],
  ['The reading', 'Hissa reads the uploaded papers and checks them against each other. Every value it reads is a proposal until a person confirms it.'],
  ['The next step', 'What is missing or does not agree is listed, with the papers behind it, so the family knows what to take to which office.'],
]

export default function Landing() {
  return (
    <MotionConfig reducedMotion="user">
      <main className="dark relative isolate flex min-h-screen flex-col justify-center overflow-hidden bg-bg px-4 py-16 text-text-primary">
        <Hero3DBackground />
        <div aria-hidden="true" className="absolute inset-0 bg-bg/40" />
        <div className="relative mx-auto w-full max-w-6xl">
          <BlurFade>
            <h1 className="page-title">Hissa</h1>
          </BlurFade>
          <BlurFade delay={0.4} className="mt-4 max-w-xl">
            <p className="text-xl font-medium">Preparing Indian land-record cases, one paper at a time.</p>
          </BlurFade>
          <ol className="mt-12 grid gap-6 sm:grid-cols-3">
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <BlurFade delay={1.2 + i * 0.9}>
                  <h2 className="card-title border-t border-border-strong pt-4">{title}</h2>
                  <p className="text-text-secondary">{text}</p>
                </BlurFade>
              </li>
            ))}
          </ol>
          <BlurFade delay={4} className="mt-12">
            <a href="/" className={buttonVariants({ variant: 'primary' })}>Sign in
              <ArrowChip />
            </a>
            <p className="mt-4 text-sm text-text-secondary">Demonstration: every person, document and office in it is synthetic.</p>
          </BlurFade>
        </div>
      </main>
    </MotionConfig>
  )
}
