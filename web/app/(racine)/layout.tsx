import type { Metadata } from 'next'
import type { ReactNode } from 'react'
import '../polices.css'
import '../global.css'
import { LOCALES, getMessages } from '@/lib/i18n'
import { ICONES } from '@/lib/marque-meta'
import { BASE_PATH, SITE_NAME, SITE_URL } from '@/lib/site'

export const metadata: Metadata = {
  metadataBase: SITE_URL ? new URL(SITE_URL) : undefined,
  title: SITE_NAME,
  description: LOCALES.map((l) => getMessages(l).avertissement).join(' '),
  alternates: {
    languages: {
      ...Object.fromEntries(LOCALES.map((l) => [l, `${BASE_PATH}/${l}/`])),
      'x-default': `${BASE_PATH}/`,
    },
  },
  icons: ICONES,
}

// La page « / » ne sert qu'à choisir la langue. Sa langue de document est l'anglais, la plus large.
export default function RootChooserLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
