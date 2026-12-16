import { useEffect, useState } from 'react'
import { LANGS, type Lang } from '@/i18n'

export const LANG_KEY = 'hissa-lang'

export function readLang(): Lang {
  try {
    const stored = localStorage.getItem(LANG_KEY) as Lang
    if (LANGS.includes(stored)) return stored
  } catch {
    // storage blocked: English
  }
  return 'en'
}

export function useLang() {
  const [lang, setLang] = useState(readLang)
  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])
  const choose = (next: Lang) => {
    try {
      localStorage.setItem(LANG_KEY, next)
    } catch {
      // still switches for this visit
    }
    setLang(next)
  }
  return [lang, choose] as const
}
