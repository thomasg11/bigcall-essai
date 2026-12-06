import Link from 'next/link'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { sectionPath } from '@/lib/routes'

// Ce que c'est : le principe, qui décide, ce que fait le moteur, ce que le site ne fait pas.
export function PageApropos({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const t = m.aproposPage
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{t.titre}</h1>
          <p className="intro">{fill(t.intro)}</p>
        </div>
      </header>
      <div className="wrap page-corps apropos">
        <section className="apropos-bloc apropos-principe" aria-labelledby="principe-titre">
          <h2 id="principe-titre">{m.principe.titre}</h2>
          <p className="principe-texte">{m.principe.enonce}</p>
          <h3 className="principe-portee-titre">{m.principe.porteeTitre}</h3>
          {m.principe.portee.map((phrase) => (
            <p key={phrase}>{phrase}</p>
          ))}
          <p className="suite">
            <Link href={sectionPath(locale, 'principe')}>{m.menu.fonctionnement.titre}</Link>
          </p>
        </section>
        <section className="apropos-bloc" aria-labelledby="qui-titre">
          <h2 id="qui-titre">{t.quiTitre}</h2>
          <p>{t.qui}</p>
        </section>
        <section className="apropos-bloc" aria-labelledby="moteur-titre">
          <h2 id="moteur-titre">{t.moteurTitre}</h2>
          <p>{t.moteur}</p>
        </section>
        <section className="apropos-bloc" aria-labelledby="pas-titre">
          <h2 id="pas-titre">{t.pasTitre}</h2>
          <ul className="apropos-pas" role="list">
            {t.pas.map((ligne) => (
              <li key={ligne}>{ligne}</li>
            ))}
          </ul>
          <p className="avertissement-discret">{m.avertissement}</p>
        </section>
      </div>
    </main>
  )
}
