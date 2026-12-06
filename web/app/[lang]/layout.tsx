import { BASE_PATH } from '@/lib/site'
import type { Metadata } from 'next'
import { notFound } from 'next/navigation'
import type { ReactNode } from 'react'
import '../polices.css'
import '../global.css'
import '../tableau.css'
import '../menus.css'
import '../pied.css'
import '../projet.css'
import '../schema.css'
import '../soutiens.css'
import { SiteHeader } from '@/components/SiteHeader'
import { SiteFooter } from '@/components/SiteFooter'
import { RevealObserver } from '@/components/RevealObserver'
import { PanelKeys } from '@/components/PanelKeys'
import { LOCALES, getMessages, isLocale } from '@/lib/i18n'
import { ICONES } from '@/lib/marque-meta'
import { SITE_URL } from '@/lib/site'

export const dynamicParams = false

export function generateStaticParams(): { lang: string }[] {
  return LOCALES.map((lang) => ({ lang }))
}

export async function generateMetadata(): Promise<Metadata> {
  return {
    metadataBase: SITE_URL ? new URL(SITE_URL) : undefined,
    icons: ICONES,
  }
}

interface LayoutProps {
  children: ReactNode
  params: Promise<{ lang: string }>
}

export default async function LangLayout({ children, params }: LayoutProps) {
  const { lang } = await params
  if (!isLocale(lang)) notFound()
  const m = getMessages(lang)
  return (
    <html lang={lang}>
      <head>
        {/* « C'est mon compte » : lu avant la première peinture pour qu'aucun bouton ne saute (public/moi.js). */}
        {/* eslint-disable-next-line @next/next/no-sync-scripts */}
        <script src={`${BASE_PATH}/moi.js`} />
      </head>
      <body>
        <a className="skip" href="#contenu">
          {m.evitement}
        </a>
        <SiteHeader locale={lang} />
        {children}
        <SiteFooter locale={lang} />
        <RevealObserver />
        <PanelKeys />
      </body>
    </html>
  )
}
