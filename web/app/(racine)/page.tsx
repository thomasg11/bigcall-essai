import Link from 'next/link'
import { LangRedirect } from '@/components/LangRedirect'
import { MarqueBigCall } from '@/components/MarqueBigCall'
import { LOCALES, getMessages } from '@/lib/i18n'
import { homePath } from '@/lib/routes'

// Sans JavaScript, les deux liens restent visibles ; avec, on part vers la langue du navigateur.
export default function RootChooser() {
  return (
    <main className="choix-langue">
      <p className="brand">
        <MarqueBigCall nommee />
      </p>
      <ul>
        {LOCALES.map((l) => {
          const m = getMessages(l)
          return (
            <li key={l} lang={l}>
              <p>{m.racine.choisir}</p>
              <Link className="bouton bouton-plein" href={homePath(l)} hrefLang={l}>
                {m.langue.choisir}
              </Link>
            </li>
          )
        })}
      </ul>
      <LangRedirect />
    </main>
  )
}
