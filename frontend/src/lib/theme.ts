import { useEffect, useState } from 'react'

export type Theme = 'light' | 'dark'

// Also read by the inline script in index.html (avoids a flash before React loads).
export const THEME_KEY = 'hissa-theme'

export function readTheme(): Theme {
  try {
    const stored = localStorage.getItem(THEME_KEY)
    if (stored === 'light' || stored === 'dark') return stored
  } catch {
    // storage blocked: fall through to the OS preference
  }
  return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function applyTheme(theme: Theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark')
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(readTheme)

  useEffect(() => applyTheme(theme), [theme])

  const toggle = () => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    try {
      localStorage.setItem(THEME_KEY, next)
    } catch {
      // still switches for this visit
    }
    setTheme(next)
  }

  return { theme, toggle }
}
