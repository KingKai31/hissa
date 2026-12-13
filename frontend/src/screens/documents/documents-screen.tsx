import { IconBadge } from '@/components/hissa/icon-badge'
import { Spotlight } from '@/components/ui/spotlight'
import { motion, useReducedMotion } from 'motion/react'
import { useRef, useState } from 'react'
import { Icon } from '@/components/hissa/icons'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { ProposedValue } from '@/components/hissa/values'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { canRead, DOCUMENT_TYPES, type CaseDocument, type DocumentType, type Running } from './model'
import { Pipeline } from './pipeline'
import { SignatureCard, TamperNotice } from './signature-result'

export type DocumentActions = {
  onUpload: (file: File, type: DocumentType) => void
  onVerify: (id: string) => void
  onRead: (id: string) => void
  onOpen?: (id: string) => void
}

/** A sheet going through a scanner slot, in place of a progress bar. */
export function PaperFeed({ filename }: { filename: string }) {
  const still = useReducedMotion()
  return (
    <div data-feed role="status" className="mt-4">
      <div aria-hidden="true" className="h-2 rounded-badge bg-text-secondary" />
      <div aria-hidden="true" className="mx-4 h-16 overflow-hidden">
        <motion.div
          initial={still ? false : { y: '-100%' }}
          animate={{ y: 0 }}
          transition={{ duration: 1.2, ease: 'linear' }}
          className="relative h-16 border-x border-b border-border-strong bg-surface p-3"
        >
          {['w-3/4', 'w-1/2', 'w-2/3'].map((width) => (
            <span key={width} className={`mb-2 block h-1 bg-border ${width}`} />
          ))}
          <span className="absolute inset-x-0 h-px animate-scan bg-accent motion-reduce:animate-none" />
        </motion.div>
      </div>
      <p className="mt-2 text-sm text-text-secondary">Feeding in {filename}…</p>
    </div>
  )
}

function UploadPanel({ hasDeceased, uploading, onUpload }: { hasDeceased: boolean; uploading: string | null; onUpload: DocumentActions['onUpload'] }) {
  const { t, code } = useI18n()
  const [type, setType] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const blocked = type === 'DEATH_CERT' && !hasDeceased
  return (
    <section aria-label={t('upload')} className="card"><Spotlight />
      <div className="grid gap-4 sm:grid-cols-3 sm:items-end">
        <label className="field-label">
          {t('documentType')}
          <select value={type} onChange={(e) => setType(e.target.value)} autoComplete="off" className="field h-12">
            <option value="">{t('choose')}</option>
            {DOCUMENT_TYPES.map((value) => (
              <option key={value} value={value}>{code(value)}</option>
            ))}
          </select>
        </label>
        <label className="field-label min-w-0">
          {t('file')}
          <input ref={input} type="file" accept="application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="field h-12 px-2.5 text-sm" />
        </label>
        <Button
          variant="primary"
          disabled={!type || !file || blocked || uploading !== null}
          onClick={() => {
            onUpload(file!, type as DocumentType)
            setFile(null)
            setType('')
            input.current!.value = ''
          }}
        >
          <Icon name="upload" />
          {t('upload')}
        </Button>
      </div>
      {blocked && <p role="alert" className="mt-2 text-sm">{t('needsDeceased')}</p>}
      {uploading !== null && <PaperFeed filename={uploading} />}
    </section>
  )
}

function Proposals({ doc }: { doc: CaseDocument }) {
  const { code } = useI18n()
  const still = useReducedMotion()
  return (
    <motion.ul
      data-proposals
      className="grid gap-3 sm:grid-cols-2"
      initial={still ? false : 'hidden'}
      animate="shown"
      variants={{ shown: { transition: { staggerChildren: 0.18 } } }}
    >
      {doc.extraction.proposals.map((p) => (
        <motion.li key={p.event_id} variants={{ hidden: { opacity: 0, y: 12 }, shown: { opacity: 1, y: 0 } }}>
          <ProposedValue
            label={code(`field.${p.field}`).replace(/^field\./, '')}
            value={p.value ?? '—'}
            source={{ documentName: code(doc.document_type), page: p.source_span.page, printedText: p.source_span.text }}
          />
        </motion.li>
      ))}
    </motion.ul>
  )
}

function DocumentCard({ doc, running, actions }: { doc: CaseDocument; running: Running | null; actions: DocumentActions }) {
  const { t, code } = useI18n()
  const { status } = doc.extraction
  return (
    <article data-document={doc.id} className="card flex flex-col gap-4"><Spotlight />
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="card-title flex items-center gap-3">
            <IconBadge name="doc" tone="accent" className="h-10 w-10" />
            {code(doc.document_type)}
            {doc.superseded && ` (${t('superseded')})`}
          </h2>
          <p className="flex flex-wrap items-center gap-2 text-xs text-text-secondary">
            <span className="code-badge">{doc.document_type}</span>
            {doc.filename}
          </p>
        </div>
        {actions.onOpen && <Button variant="ghost" onClick={() => actions.onOpen!(doc.id)}>Open PDF</Button>}
      </header>
      {doc.tampered && <TamperNotice recordedHash={doc.content_sha256} />}
      <Pipeline doc={doc} running={running} />
      {!doc.tampered && (
        <>
          {doc.verification_result && <SignatureCard result={doc.verification_result} />}
          <div className="flex flex-wrap gap-3 empty:hidden">
            {doc.verification_result === null && (
              <Button variant="primary" disabled={running !== null} onClick={() => actions.onVerify(doc.id)}>{t('verify')}</Button>
            )}
            {canRead(doc.verification_result) && status !== 'COMPLETED' && (
              <Button variant="primary" disabled={running !== null} onClick={() => actions.onRead(doc.id)}>
                {t('readValues')}
              </Button>
            )}
          </div>
          {status !== 'NOT_RUN' && status !== 'COMPLETED' && running !== 'read' && (
            <p data-seam-failure={status} className="rounded-card border border-border-strong bg-surface-muted p-3 text-sm">
              The machine could not read this document. The case continues; enter the values by hand.
              <small className="block text-text-secondary">{status}</small>
            </p>
          )}
          {status === 'COMPLETED' && <Proposals doc={doc} />}
        </>
      )}
    </article>
  )
}

export function DocumentsScreen({ query, hasDeceased, uploading, busy, ...actions }: {
  query: LoadQuery<CaseDocument[]>
  hasDeceased: boolean
  /** Name of the file being uploaded, if any. */
  uploading: string | null
  /** Which step is in flight, per document id. */
  busy: Record<string, Running | undefined>
} & DocumentActions) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <div className="max-w-3xl">
      <h1 className="page-title mb-10">{t('documents')}</h1>
      <UploadPanel hasDeceased={hasDeceased} uploading={uploading} onUpload={actions.onUpload} />
      <div className="mt-6 flex flex-col gap-6">
        <Load query={query} empty="noDocuments" isEmpty={(d) => d.length === 0}>
          {(documents) => documents.map((doc) => <DocumentCard key={doc.id} doc={doc} running={busy[doc.id] ?? null} actions={actions} />)}
        </Load>
      </div>
      </div>
    </main>
  )
}
