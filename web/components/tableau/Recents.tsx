import Link from 'next/link'
import { type Locale, getMessages } from '@/lib/i18n'
import type { Tableau } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'
import { Nouvelle } from './Nouvelle'
import { PersonneFiche } from './PersonneFiche'

interface RecentsProps {
  locale: Locale
  tableau: Tableau
}

const NOUVELLES_ACCUEIL = 6

// Le bas de l'accueil : les dernières nouvelles et les personnes, côte à côte.
export function Recents({ locale, tableau }: RecentsProps) {
  const a = getMessages(locale).accueil
  return (
    <div className="wrap recents">
      <section id="nouvelles" className="recents-fil" aria-labelledby="nouvelles-titre">
        <h2 id="nouvelles-titre">{a.nouvellesTitre}</h2>
        <ol className="fil" role="list">
          {tableau.fil.slice(0, NOUVELLES_ACCUEIL).map((n, i) => (
            <li key={`${n.date}-${n.ordre}-${i}`}>
              <Nouvelle n={n} projets={tableau.projets} locale={locale} avecDetail={false} />
            </li>
          ))}
        </ol>
        <p className="suite">
          <Link href={sectionPath(locale, 'nouvelles')}>{a.toutesNouvelles}</Link>
        </p>
      </section>
      <section id="personnes" className="recents-personnes" aria-labelledby="personnes-titre">
        <h2 id="personnes-titre">{a.personnesTitre}</h2>
        <ul className="personnes" role="list">
          {tableau.personnes.map((p) => (
            <li key={p.compte}>
              <PersonneFiche p={p} projets={tableau.projets} locale={locale} />
            </li>
          ))}
        </ul>
        <p className="suite">
          <Link href={sectionPath(locale, 'personnes')}>{a.toutesPersonnes}</Link>
        </p>
      </section>
    </div>
  )
}
