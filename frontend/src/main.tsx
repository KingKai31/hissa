import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { DesignSystemPage } from '@/pages/DesignSystemPage'
import { OverviewPreview } from '@/pages/OverviewPreview'
import { App } from '@/app/app'
import { DefectsPreview } from '@/pages/DefectsPreview'
import { DocumentsPreview } from '@/pages/DocumentsPreview'
import '@/styles/index.css'

const VIEWS = { design: DesignSystemPage, overview: OverviewPreview, documents: DocumentsPreview, defects: DefectsPreview }
const view = new URLSearchParams(location.search).get('view')
// The previews show sample data: development only.
const Page = (import.meta.env.DEV && VIEWS[view as keyof typeof VIEWS]) || App

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Page />
  </StrictMode>,
)
