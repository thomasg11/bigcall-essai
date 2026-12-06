import Link from 'next/link'
import { type Locale, fill, getMessages, jourCourt } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'
import { personnePath, sectionPath } from '@/lib/routes'
import { DEPOT_PUBLIC } from '@/lib/depot'
import { pluriel } from '../menus/menusNav'
import { Arobase, Monogramme } from '../Monogramme'

const ARRIVEES_MONTREES = 4

// Le bandeau du haut de chaque page : combien de personnes sont sur les projets, comment rejoindre, et les
// dernières arrivées avec leur date (absolue, lue dans les données : rien de « en direct » sur un site statique).
// Il remplace l'ancien bandeau de la dernière nouvelle, qui passe dans le cadran de l'accueil.
export function Bandeau({ locale }: { locale: Locale }) {
  const { bandeauPersonnes: b, moi } = getMessages(locale)
  const { personnes } = lireTableau()
  // Le compte et les arrivées sont ceux des projets : une personne venue du registre seul n'y figure pas.
  const surLesProjets = personnes.filter((p) => p.projets.length > 0)
  const recents = [...surLesProjets].sort((x, y) => y.arrivee.localeCompare(x.arrivee) || x.compte.localeCompare(y.compte)).slice(0, ARRIVEES_MONTREES)
  return (
    <div className="bandeau" data-inertable="">
      <div className="wrap bandeau-ligne">
        <p className="bandeau-compte">
          {pluriel(b.personnes, surLesProjets.length)}
        </p>
        <p className="bandeau-rejoindre" data-participants={personnes.map((p) => p.compte).join(' ')}>
          <span className="si-pas-moi">
            <Link href={sectionPath(locale, 'agent')}>{b.rejoindre}</Link>
            <span className="bandeau-attente">{DEPOT_PUBLIC ? b.ligne : b.attente}</span>
          </span>
          {personnes.map((p) => (
            <span key={p.compte} className="si-moi" data-pour={p.compte}>
              <Link href={personnePath(locale, p.compte)}>{fill(moi.bandeau, { compte: p.compte })}</Link>
            </span>
          ))}
        </p>
        {recents.length > 0 ? (
          <ul className="bandeau-arrivees" role="list" aria-label={b.arrivees}>
            {recents.map((p) => (
              <li key={p.compte} className="arrivee">
                <Monogramme compte={p.compte} taille={24} />
                <Arobase compte={p.compte} locale={locale} />
                <time dateTime={p.arrivee}>{fill(b.depuis, { date: jourCourt(p.arrivee, locale) })}</time>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  )
}
