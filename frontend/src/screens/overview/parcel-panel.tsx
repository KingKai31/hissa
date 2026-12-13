import { Spotlight } from '@/components/ui/spotlight'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import type { Parcel } from './model'

const FIELDS = ['survey', 'village', 'hissa'] as const

export function ParcelPanel({ parcel, onDeclare }: { parcel: Parcel | null; onDeclare: (parcel: Parcel) => void }) {
  const { t } = useI18n()
  const [draft, setDraft] = useState({ survey: '', village: '', hissa: '' })
  return (
    <section id="parcel" aria-labelledby="parcel-heading" className="card"><Spotlight />
      <h2 id="parcel-heading" className="card-title">{t('parcel')}</h2>
      {parcel ? (
        <dl className="mt-4 grid grid-cols-2 gap-4">
          {FIELDS.map((key) => (
            <div key={key}>
              <dt className="text-sm text-text-secondary">{t(key)}</dt>
              <dd className="mt-2">{parcel[key] ?? '—'}</dd>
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
            <label key={key} className="field-label mt-4">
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
                className="field"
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
