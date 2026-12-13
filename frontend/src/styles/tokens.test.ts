import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { cn } from '@/lib/cn'
import { THEME_KEY } from '@/lib/theme'

const css = readFileSync(new URL('./tokens.css', import.meta.url), 'utf8')

function tokens(selector: string) {
  const block = css.split(`${selector} {`)[1].split('}')[0]
  return Object.fromEntries(
    [...block.matchAll(/--color-([\w-]+): (\d+) (\d+)% (\d+)%;/g)].map((m) => [
      m[1],
      rgb(Number(m[2]), Number(m[3]) / 100, Number(m[4]) / 100),
    ]),
  )
}

function rgb(h: number, s: number, l: number) {
  const f = (n: number) => {
    const k = (n + h / 30) % 12
    return 255 * (l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)))
  }
  return [f(0), f(8), f(4)]
}

function contrast(a: number[], b: number[]) {
  const lum = (rgb: number[]) => {
    const [r, g, bl] = rgb.map((c) => {
      const s = c / 255
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl
  }
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const light = tokens('\n:root')
const dark = tokens(':root.dark')

it('defines the same tokens in both themes', () => {
  expect(Object.keys(dark)).toEqual(Object.keys(light))
})

describe.each([
  ['light', light],
  ['dark', dark],
])('%s contrast (WCAG AA)', (_, t) => {
  // Every pair a component actually puts together; all collected so one run lists all failures.
  const page = ['bg', 'surface', 'surface-muted']
  const text = ['text-primary', 'text-secondary', 'text-tertiary', 'accent-text', 'success', 'warning', 'danger', 'info']
  const pairs: [string, string, number][] = [
    ...page.flatMap((bg) => text.map((fg): [string, string, number] => [fg, bg, 4.5])),
    ...page.map((bg): [string, string, number] => ['border-strong', bg, 3]),
    ...['text-primary', 'text-secondary'].flatMap((fg) =>
      ['proposed-bg', 'accent-subtle', 'warning-subtle', 'danger-subtle'].map((bg): [string, string, number] => [fg, bg, 4.5]),
    ),
    ['accent-text', 'accent-subtle', 4.5],
    ['warning', 'warning-subtle', 4.5],
    ['danger', 'danger-subtle', 4.5],
    ['success', 'success-subtle', 4.5],
    ['text-primary', 'success-subtle', 4.5],
    ['text-secondary', 'success-subtle', 4.5],
    ['text-primary', 'notice', 4.5],
    ['text-tertiary', 'surface', 4.5],
    ['warning', 'proposed-bg', 4.5],
    ['accent-contrast', 'accent', 4.5],
    ['accent-contrast', 'accent-hover', 4.5],
    ['proposed-border', 'proposed-bg', 3],
    ['proposed-border', 'surface', 3],
    ['accent', 'surface', 3],
  ]
  it('every pair passes', () => {
    const failures = pairs
      .map(([fg, bg, min]) => ({ pair: `${fg} on ${bg}`, ratio: +contrast(t[fg], t[bg]).toFixed(2), min }))
      .filter((r) => r.ratio < r.min)
    expect(failures).toEqual([])
  })
})

it('cn lets the later class win', () => {
  expect(cn('px-4 text-text', false, 'px-2')).toBe('text-text px-2')
  expect(cn('text-lg text-text', 'text-xl')).toBe('text-text text-xl')
})

it('index.html reads the same storage key as theme.ts', () => {
  expect(readFileSync('index.html', 'utf8')).toContain(`'${THEME_KEY}'`)
})
