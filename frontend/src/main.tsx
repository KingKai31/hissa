import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { DesignSystemPage } from '@/pages/DesignSystemPage'
import { OverviewPreview } from '@/pages/OverviewPreview'
import '@/styles/index.css'

const Page = new URLSearchParams(location.search).get('view') === 'overview' ? OverviewPreview : DesignSystemPage

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Page />
  </StrictMode>,
)
