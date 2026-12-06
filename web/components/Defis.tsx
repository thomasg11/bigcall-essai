import Link from 'next/link'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { listeProjets } from '@/lib/projets/ordre.mjs'
import type { Tableau } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'
import { ProjetCarte } from './DefiCarte'
import { RangeeFleches } from './RangeeFleches'

// Sur l'accueil, la rangée montre au plus ce nombre de projets ; la page Projets les montre tous.
const RANGEE_MAX = 8

interface ProjetsProps {
  locale: Locale
  tableau: Tableau
  // Sur la page « Projets », le titre de la page est déjà le h1 et la liste est complète.
  titre?: boolean
}

// Les projets en cartes, dans l'ordre de listeProjets (personnes, activité, dernière nouvelle, nom).
// Accueil : une rangée qui défile horizontalement quand elle déborde, avec des flèches ajoutées par
// JavaScript ; sans lui, le défilement natif suffit. Page Projets : la liste complète, en grille.
export function Projets({ locale, tableau, titre = true }: ProjetsProps) {
  const a = getMessages(locale).accueil
  const r = getMessages(locale).rangee
  const tous = listeProjets(tableau.projets, tableau.fil, locale)
  const vues = titre ? tous.slice(0, RANGEE_MAX) : tous
  const liste = (
    <ul id={titre ? 'rangee-projets' : undefined} className={titre ? 'cartes cartes-rangee' : 'cartes'} role="list" aria-label={titre ? r.rangeeLabel : undefined}>
      {vues.map((vue) => (
        <li key={vue.projet.slug}>
          <ProjetCarte vue={vue} fil={tableau.fil} projets={tableau.projets} locale={locale} />
        </li>
      ))}
    </ul>
  )
  return (
    <section id="projets" className="section" aria-labelledby={titre ? 'projets-titre' : undefined} aria-label={titre ? undefined : a.projetsTitre}>
      <div className="wrap">
        {titre ? (
          <div className="section-tete rangee-tete">
            <div>
              <h2 id="projets-titre">{a.projetsTitre}</h2>
              <p className="section-intro">{a.projetsIntro}</p>
            </div>
            <div className="rangee-outils">
              <RangeeFleches cible="rangee-projets" precedent={r.rangeePrecedent} suivant={r.rangeeSuivant} />
              <Link href={sectionPath(locale, 'projets')} className="rangee-tous">
                {fill(r.tousProjets, { n: String(tous.length) })}
              </Link>
            </div>
          </div>
        ) : null}
        {liste}
      </div>
    </section>
  )
}
