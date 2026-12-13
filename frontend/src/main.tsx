import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { DesignSystemPage } from '@/pages/DesignSystemPage'
import { OverviewPreview } from '@/pages/OverviewPreview'
import { DefectsPreview } from '@/pages/DefectsPreview'
import { DocumentsPreview } from '@/pages/DocumentsPreview'
import '@/styles/index.css'

const VIEWS = { overview: OverviewPreview, documents: DocumentsPreview, defects: DefectsPreview }
const view = new URLSearchParams(location.search).get('view')
const Page = VIEWS[view as keyof typeof VIEWS] ?? DesignSystemPage

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Page />
  </StrictMode>,
)
