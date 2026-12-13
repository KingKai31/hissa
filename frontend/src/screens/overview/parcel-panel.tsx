import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import type { Parcel } from './model'

const FIELDS = ['survey', 'village', 'hissa'] as const

export function ParcelPanel({ parcel, onDeclare }: { parcel: Parcel | null; onDeclare: (parcel: Parcel) => void }) {
  const { t } = useI18n()
  const [draft, setDraft] = useState({ survey: '', village: '', hissa: '' })
  return (
    <section id="parcel" aria-labelledby="parcel-heading" className="rounded-card border border-border bg-surface p-4">
      <h2 id="parcel-heading" className="text-lg font-semibold">{t('parcel')}</h2>
      {parcel ? (
        <dl className="mt-2 grid grid-cols-2 gap-2">
          {FIELDS.map((key) => (
            <div key={key}>
              <dt className="text-sm text-text-secondary">{t(key)}</dt>
              <dd>{parcel[key] ?? '—'}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <form
          autoComplete="off"
          className="mt-1"
          onSubmit={(e) => {
            e.preventDefault()
            onDeclare({ survey: draft.survey.trim(), village: draft.village.trim(), hissa: draft.hissa.trim() || null })
          }}
        >
          <p className="text-sm text-text-secondary">{t('parcelHelp')}</p>
          {FIELDS.map((key) => (
            <label key={key} className="mt-3 block text-sm font-medium">
              {t(key)}
              <input
                type="text"
                value={draft[key]}
                onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
                autoComplete="off"
                autoCorrect="off"
                spellCheck={false}
                data-lpignore="true"
                data-1p-ignore="true"
                className="mt-1 block min-h-touch w-full rounded-control border border-border-strong bg-surface px-3 text-base font-normal"
              />
            </label>
          ))}
          <Button type="submit" className="mt-3" disabled={!draft.survey.trim() || !draft.village.trim()}>
            {t('declareParcel')}
          </Button>
        </form>
      )}
    </section>
  )
}
