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
      // Saturated pairs for icon circles only.
      'icon-accent': token('icon-accent'),
      'icon-accent-bg': token('icon-accent-bg'),
      'icon-success': token('icon-success'),
      'icon-success-bg': token('icon-success-bg'),
      'icon-warning': token('icon-warning'),
      'icon-warning-bg': token('icon-warning-bg'),
      'icon-danger': token('icon-danger'),
      'icon-danger-bg': token('icon-danger-bg'),
      'icon-info': token('icon-info'),
      'icon-info-bg': token('icon-info-bg'),
      'icon-neutral': token('icon-neutral'),
      'icon-neutral-bg': token('icon-neutral-bg'),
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
    // Semantic only.
    borderRadius: { none: '0px', badge: '6px', field: '8px', card: '12px', control: '8px', pill: '9999px' },
    fontSize: {
      xs: ['12px', { lineHeight: 'var(--lh-xs, 1.5)' }],
      sm: ['14px', { lineHeight: 'var(--lh-sm, 1.55)' }],
      base: ['16px', { lineHeight: 'var(--lh-base, 1.6)' }],
      lg: ['18px', { lineHeight: 'var(--lh-lg, 1.5)' }],
      xl: ['22px', { lineHeight: 'var(--lh-xl, 1.4)' }],
      '2xl': ['28px', { lineHeight: 'var(--lh-2xl, 1.3)' }],
      '3xl': ['36px', { lineHeight: 'var(--lh-3xl, 1.2)' }],
    },
    fontWeight: { normal: '400', medium: '500', semibold: '600', bold: '700' },
    extend: {
      fontFamily: {
        sans: ['var(--font-sans)'],
        // Quoted statutory text only.
        statute: ['"Iowan Old Style"', '"Palatino Linotype"', '"Book Antiqua"', '"Noto Serif"', 'Georgia', 'serif'],
      },
      // 44px touch target; not part of the spacing scale.
      minHeight: { touch: '44px' },
      boxShadow: {
        button: '0 1px 2px rgb(16 24 40 / 0.06)',
        card: '0 1px 3px rgb(16 24 40 / 0.07), 0 1px 2px rgb(16 24 40 / 0.04)',
        raised: '0 12px 28px -8px rgb(16 24 40 / 0.14), 0 4px 8px -4px rgb(16 24 40 / 0.06)',
      },
      transitionTimingFunction: { DEFAULT: 'cubic-bezier(0, 0, 0.2, 1)' },
      // One-shot only, never looped. Opacity and transform.
      keyframes: {
        fade: { from: { opacity: '0' }, to: { opacity: '1' } },
        travel: { '0%': { transform: 'translateX(-100%)', opacity: '0' }, '50%': { opacity: '1' }, '100%': { transform: 'translateX(400%)', opacity: '0' } },
        scan: { '0%': { top: '0%' }, '100%': { top: '100%' } },
        transmit: { '0%': { backgroundPosition: '0 0' }, '100%': { backgroundPosition: '24px 24px' } },
        ring: { '0%': { transform: 'scale(1)', opacity: '0.7' }, '100%': { transform: 'scale(1.7)', opacity: '0' } },
      },
      animation: {
        fade: 'fade 200ms ease-out',
        travel: 'travel 400ms ease-out both',
        scan: 'scan 0.9s ease-in-out infinite alternate',
        transmit: 'transmit 0.6s linear infinite',
        ring: 'ring 1.2s ease-out infinite',
      },
    },
  },
} satisfies Config
