import type { Config } from 'tailwindcss'

// Colours live in src/styles/tokens.css (light and dark); this file only names them.
const token = (name: string) => `hsl(var(--color-${name}) / <alpha-value>)`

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
      'text-primary': token('text-primary'),
      'text-secondary': token('text-secondary'),
      'text-tertiary': token('text-tertiary'),
      accent: token('accent'),
      'accent-text': token('accent-text'),
      'accent-hover': token('accent-hover'),
      'accent-subtle': token('accent-subtle'),
      'accent-contrast': token('accent-contrast'),
      'proposed-border': token('proposed-border'),
      'proposed-bg': token('proposed-bg'),
      success: token('success'),
      'success-subtle': token('success-subtle'),
      notice: token('notice'),
      warning: token('warning'),
      'warning-subtle': token('warning-subtle'),
      danger: token('danger'),
      'danger-subtle': token('danger-subtle'),
      info: token('info'),
      overlay: token('overlay'),
    },
    spacing: {
      0: '0px',
      px: '1px',
      0.5: '2px',
      1: '4px',
      1.5: '6px',
      2: '8px',
      2.5: '10px',
      3: '12px',
      4: '16px',
      5: '20px',
      6: '24px',
      8: '32px',
      10: '40px',
      12: '48px',
      16: '64px',
    },
    // Semantic only: there is deliberately no `full`, so no pill shapes.
    borderRadius: { none: '0px', badge: '4px', control: '6px', card: '10px' },
    fontSize: {
      xs: ['12px', { lineHeight: '1.5' }],
      sm: ['14px', { lineHeight: '1.5' }],
      base: ['16px', { lineHeight: '1.6' }],
      lg: ['19px', { lineHeight: '1.5' }],
      xl: ['23px', { lineHeight: '1.4' }],
      '2xl': ['28px', { lineHeight: '1.35' }],
      '3xl': ['33px', { lineHeight: '1.3' }],
    },
    fontWeight: { normal: '400', medium: '500', semibold: '600' },
    extend: {
      fontFamily: { sans: ['var(--font-sans)'] },
      // 44px touch target; not part of the spacing scale.
      minHeight: { touch: '44px' },
      boxShadow: {
        button: '0 1px 2px rgba(0,0,0,0.05)',
        card: '0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04)',
      },
      // Movement only; every use carries motion-reduce:animate-none.
      keyframes: {
        rippling: { '0%': { opacity: '0.3', transform: 'scale(0)' }, '100%': { opacity: '0', transform: 'scale(2)' } },
        ring: { '0%': { transform: 'scale(1)', opacity: '0.7' }, '100%': { transform: 'scale(1.7)', opacity: '0' } },
        transmit: { '0%': { backgroundPosition: '0 0' }, '100%': { backgroundPosition: '24px 24px' } },
        scan: { '0%': { top: '0%' }, '100%': { top: '100%' } },
      },
      animation: {
        rippling: 'rippling 600ms ease-out forwards',
        ring: 'ring 1.2s ease-out infinite',
        transmit: 'transmit 0.6s linear infinite',
        scan: 'scan 0.9s ease-in-out infinite alternate',
      },
    },
  },
} satisfies Config
