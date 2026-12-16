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

const LangContext = createContext<Lang>('en')

export function I18nProvider({ lang, children }: { lang: Lang; children: ReactNode }) {
  return (
    <LangContext.Provider value={lang}>
      <div lang={lang}>{children}</div>
    </LangContext.Provider>
  )
}

export function useI18n() {
  const lang = useContext(LangContext)
  const table: Record<string, string> = tables[lang]
  return {
    lang,
    t: (key: Key) => table[key],
    /** A server code's words; the code itself if there are none. */
    code: (key: string) => table[alias[key] ?? key] ?? key,
  }
}
