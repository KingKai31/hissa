import { useI18n } from '@/i18n'
import type { BlockCode } from './model'

const block = (name: 'noPrimary' | 'noResult' | 'unchecked' | 'noSignature' | 'pending') =>
  ({ title: `block.${name}.title`, blocking: `block.${name}.why`, unblock: `block.${name}.next` }) as const

export const BLOCKS: Record<BlockCode, ReturnType<typeof block>> = {
  BLOCKED_NO_PRIMARY: block('noPrimary'),
  BLOCKED_NO_RESULT: block('noResult'),
  BLOCKED_UNVERIFIED: block('unchecked'),
  BLOCKED_NO_SIGNATURE: block('noSignature'),
  BLOCKED_DISPOSITION_PENDING: block('pending'),
}

export function BlockedNotice({ code }: { code: BlockCode }) {
  const { t } = useI18n()
  const words = BLOCKS[code]
  return (
    <section data-block={code} className="rounded-card border border-dashed border-border-strong p-4 sm:p-6">
      <h2 className="card-title ">
        {t(words.title)}
      </h2>
      <p className="code-badge">{code}</p>
      <p className="mt-2">{t(words.blocking)}</p>
      <p className="mt-2">
        <span className="font-semibold">{t('block.toMoveOn')} </span>
        {t(words.unblock)}
      </p>
    </section>
  )
}
