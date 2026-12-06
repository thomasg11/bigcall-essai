import Link from 'next/link'
import { type Locale, dateCourte, getMessages } from '@/lib/i18n'
import type { Compteurs, NouvelleFil } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'
import { Compteur } from './graphiques/Compteur'
import { titreNouvelle } from './tableau/Nouvelle'

interface HeroProps {
  locale: Locale
  compteurs: Compteurs
  derniere: NouvelleFil | undefined
  projets: readonly ProjetVue[]
}

type Formes = { un: string; plusieurs: string }
const forme = (f: Formes, n: number): string => (n === 1 ? f.un : f.plusieurs)

// Le haut de l'accueil : l'accroche, une phrase, la dernière nouvelle, et les trois compteurs du tableau,
// calculés à la construction. La date du relevé est dans le pied de page.
export function Hero({ locale, compteurs, derniere, projets }: HeroProps) {
  const m = getMessages(locale)
  const a = m.accueil
  const c = a.compteurs
  return (
    <section className="hero" aria-labelledby="accroche">
      <div className="wrap hero-grille">
        <div className="hero-texte">
          {/* L'accroche reste en anglais dans les deux versions. */}
          <h1 id="accroche" lang="en" className="accroche">
            {a.accroche.map((ligne) => (
              <span key={ligne} className="accroche-ligne">
                {ligne}{' '}
              </span>
            ))}
          </h1>
          <p className="intro">{a.intro}</p>
          {derniere ? (
            <p className="hero-nouvelle">
              <span className="hero-nouvelle-label">{m.bandeau.label}</span>
              <time dateTime={derniere.date}>{dateCourte(derniere.date, locale)}</time>
              <Link href={sectionPath(locale, 'nouvelles')}>{titreNouvelle(derniere, projets, locale)}</Link>
            </p>
          ) : null}
          <p className="avertissement-discret">{m.avertissement}</p>
        </div>
        <section className="cadran" aria-labelledby="compteurs-titre">
          <h2 id="compteurs-titre" className="sr-only">
            {a.compteursTitre}
          </h2>
          <dl className="compteurs">
            <Compteur categorie="projets" valeur={compteurs.projets} libelle={forme(c.projets, compteurs.projets)} />
            <Compteur categorie="personnes" valeur={compteurs.participants} libelle={forme(c.participants, compteurs.participants)} />
            <Compteur categorie="decisions" valeur={compteurs.decisions} libelle={forme(c.decisions, compteurs.decisions)} />
          </dl>
        </section>
      </div>
    </section>
  )
}
