import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { cn } from '@/lib/cn'
import { THEME_KEY } from '@/lib/theme'

const css = readFileSync(new URL('./tokens.css', import.meta.url), 'utf8')

function tokens(selector: string) {
  const block = css.split(`${selector} {`)[1].split('}')[0]
  return Object.fromEntries(
    [...block.matchAll(/--color-([\w-]+): (\d+) (\d+) (\d+);/g)].map((m) => [
      m[1],
      [Number(m[2]), Number(m[3]), Number(m[4])],
    ]),
  )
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
  it.each(['bg', 'surface', 'surface-muted'])('text on %s', (bg) => {
    for (const fg of ['text', 'text-muted', 'accent', 'danger']) {
      expect(contrast(t[fg], t[bg]), fg).toBeGreaterThanOrEqual(4.5)
    }
    expect(contrast(t['border-strong'], t[bg])).toBeGreaterThanOrEqual(3)
  })
  it('button text on accent', () => {
    for (const bg of ['accent', 'accent-hover']) {
      expect(contrast(t['accent-contrast'], t[bg])).toBeGreaterThanOrEqual(4.5)
    }
  })
})

it('cn lets the later class win', () => {
  expect(cn('px-4 text-text', false, 'px-2')).toBe('text-text px-2')
  expect(cn('text-lg text-text', 'text-xl')).toBe('text-text text-xl')
})

it('index.html reads the same storage key as theme.ts', () => {
  expect(readFileSync('index.html', 'utf8')).toContain(`'${THEME_KEY}'`)
})
