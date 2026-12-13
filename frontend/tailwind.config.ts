import type { Config } from 'tailwindcss'

// Colours live in src/styles/tokens.css; this file only names them.
const token = (name: string) => `rgb(var(--color-${name}) / <alpha-value>)`

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    // Replaces (not extends) Tailwind's palette and scales, so off-system values don't exist.
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      bg: token('bg'),
      surface: token('surface'),
      'surface-muted': token('surface-muted'),
      border: token('border'),
      'border-strong': token('border-strong'),
      text: token('text'),
      'text-muted': token('text-muted'),
      accent: token('accent'),
      'accent-hover': token('accent-hover'),
      'accent-contrast': token('accent-contrast'),
      danger: token('danger'),
      overlay: token('overlay'),
    },
    // 4px base grid.
    spacing: {
      0: '0px',
      px: '1px',
      0.5: '0.125rem',
      1: '0.25rem',
      2: '0.5rem',
      3: '0.75rem',
      4: '1rem',
      5: '1.25rem',
      6: '1.5rem',
      8: '2rem',
      10: '2.5rem',
      11: '2.75rem', // minimum touch target
      12: '3rem',
      16: '4rem',
      20: '5rem',
      24: '6rem',
    },
    borderRadius: {
      none: '0px',
      sm: '2px',
      DEFAULT: '4px',
      md: '6px',
      lg: '8px',
    },
    // 16px base, ratio 1.25.
    fontSize: {
      xs: ['0.8rem', { lineHeight: '1.5' }],
      base: ['1rem', { lineHeight: '1.6' }],
      lg: ['1.25rem', { lineHeight: '1.5' }],
      xl: ['1.5625rem', { lineHeight: '1.4' }],
      '2xl': ['1.953rem', { lineHeight: '1.35' }],
      '3xl': ['2.441rem', { lineHeight: '1.3' }],
    },
    extend: {
      fontFamily: { sans: ['var(--font-sans)'] },
    },
  },
} satisfies Config
