import type { Metadata } from 'next'
import Link from 'next/link'
import './polices.css'
import './global.css'
import { MarqueBigCall } from '@/components/MarqueBigCall'
import { LOCALES, getMessages } from '@/lib/i18n'
import { homePath } from '@/lib/routes'
import { ICONES } from '@/lib/marque-meta'
import { SITE_NAME } from '@/lib/site'

export const metadata: Metadata = {
  title: `404 · ${SITE_NAME}`,
  icons: ICONES,
}

// Page des adresses inconnues : les deux langues, côte à côte.
export default function GlobalNotFound() {
  return (
    <html lang="en">
      <body>
        <main className="choix-langue">
          <p className="brand">
            <MarqueBigCall nommee />
          </p>
          <ul>
            {LOCALES.map((l, i) => {
              const t = getMessages(l).introuvable
              const Titre = i === 0 ? 'h1' : 'h2'
              return (
                <li key={l} lang={l}>
                  <Titre>{t.titre}</Titre>
                  <p>{t.texte}</p>
                  <Link className="bouton bouton-plein" href={homePath(l)} hrefLang={l}>
                    {t.retour}
                  </Link>
                </li>
              )
            })}
          </ul>
        </main>
      </body>
    </html>
  )
}
