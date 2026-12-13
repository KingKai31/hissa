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
    borderRadius: { none: '0px', badge: '12px', field: '14px', card: '18px', control: '9999px', pill: '9999px' },
    fontSize: {
      xs: ['12px', { lineHeight: '1.5' }],
      sm: ['14px', { lineHeight: '1.5' }],
      base: ['16px', { lineHeight: '1.7' }],
      lg: ['19px', { lineHeight: '1.5' }],
      xl: ['23px', { lineHeight: '1.4' }],
      '2xl': ['28px', { lineHeight: '1.35' }],
      '3xl': ['33px', { lineHeight: '1.3' }],
    },
    fontWeight: { normal: '400', medium: '500', semibold: '600', bold: '700' },
    extend: {
      fontFamily: { sans: ['var(--font-sans)'] },
      // 44px touch target; not part of the spacing scale.
      minHeight: { touch: '44px' },
      boxShadow: {
        button: '0 1px 2px rgba(0,0,0,0.05)',
        card: '0 8px 24px rgba(0,0,0,0.06)',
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
