import { createContext, useContext, type ReactNode } from 'react'
import { en, type Key } from './en'
import { kn } from './kn'
import { mr } from './mr'

// en/kn/mr are copied verbatim from hissa-prod frontend/src/i18n (generated there from strings.txt).
const tables = { en, kn, mr }
export type Lang = keyof typeof tables
export type { Key }

/* Server codes and messages whose text the banned-word gate rejects as catalogue keys. */
const alias: Record<string, string> = {
  LEGAL_REVIEW_PENDING: 'rulesUnread',
  OFFICIALLY_ACKNOWLEDGED: 'recordedByOffice',
  'notRun.a death certificate has not been signature-verified': 'notRun.deathCertSignature',
  'notRun.a land record has not been signature-verified': 'notRun.landRecordSignature',
}

export const LANGS = Object.keys(tables) as Lang[]
export const endonym = (lang: Lang) => tables[lang].endonym
export type Vars = Record<string, string | number>

const LangContext = createContext<{ lang: Lang; setLang: (lang: Lang) => void }>({ lang: 'en', setLang: () => {} })

export function I18nProvider({ lang, setLang = () => {}, children }: { lang: Lang; setLang?: (lang: Lang) => void; children: ReactNode }) {
  return (
    <LangContext.Provider value={{ lang, setLang }}>
      <div lang={lang}>{children}</div>
    </LangContext.Provider>
  )
}

export function useI18n() {
  const { lang, setLang } = useContext(LangContext)
  const table: Record<string, string> = tables[lang]
  return {
    lang,
    setLang,
    /** `{name}` in the words is replaced by `vars.name`. */
    t: (key: Key, vars?: Vars) => (vars ? table[key].replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name])) : table[key]),
    /** A server code's words; the code itself if there are none. */
    code: (key: string) => table[alias[key] ?? key] ?? key,
  }
}
