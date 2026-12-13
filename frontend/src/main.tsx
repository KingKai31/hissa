import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { DesignSystemPage } from '@/pages/DesignSystemPage'
import '@/styles/index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <DesignSystemPage />
  </StrictMode>,
)
