import Link from 'next/link'
import { MarqueBigCall } from './MarqueBigCall'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'
import { LIENS_SOCIAUX } from '@/lib/site'
import { structureNav } from './menus/menusNav'
import { Arobase } from './Monogramme'
import { Icone } from './pied/Icone'

interface SiteFooterProps {
  locale: Locale
}

// Le pied de page « plan du site » : la marque, l'accroche et les liens qui existent (le flux Atom, puis
// les comptes de LIENS_SOCIAUX, vide aujourd'hui) ; à droite le plan, lu dans la même structure que les
// menus ; en bas l'année et la personne arrivée la première sur les projets, lues dans les données.
export function SiteFooter({ locale }: SiteFooterProps) {
  const m = getMessages(locale)
  const p = m.pied
  const { releve, personnes } = lireTableau()
  const fondateur = personnes.find((x) => x.projets.length > 0)
  return (
    <footer className="pied" data-inertable="">
      <div className="wrap">
        <div className="pied-haut">
          <div className="pied-marque">
            <p className="marque">
              <MarqueBigCall nommee />
            </p>
            {/* La même accroche qu'en tête de l'accueil, en anglais dans les deux versions. */}
            <p lang="en" className="pied-accroche">
              {m.accueil.accroche.join(' ')}
            </p>
            <ul className="pied-icones" role="list" aria-label={fill(p.liens)}>
              <li>
                <Link href={sectionPath(locale, 'suivre')} className="pied-icone" aria-label={p.fluxIcone} title={p.fluxIcone}>
                  <Icone genre="atom" />
                </Link>
              </li>
              {LIENS_SOCIAUX.map((l) => (
                <li key={l.url}>
                  <a href={l.url} className="pied-icone" aria-label={l.libelle} title={l.libelle} rel="me noopener">
                    <Icone genre={l.genre} />
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <nav className="pied-plan" aria-label={p.plan}>
            {structureNav(locale).map((g) => (
              <section key={g.cle} className="pied-colonne" aria-labelledby={`pied-${g.cle}`}>
                <h2 id={`pied-${g.cle}`} className="pied-titre">
                  {g.titre}
                </h2>
                <ul role="list">
                  {g.entrees.map((e) => (
                    <li key={e.href}>
                      <Link href={e.href}>{e.titre}</Link>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </nav>
        </div>
        <div className="pied-bas">
          <p>{fill(p.copyright, { annee: releve.slice(0, 4) })}</p>
          <p className="pied-releve">
            {m.avertissement}{' '}
            <time dateTime={releve}>{fill(p.releve, { date: dateCourte(releve, locale) })}</time>
          </p>
          {fondateur ? (
            <p>
              {p.parQui} <Arobase compte={fondateur.compte} locale={locale} />
            </p>
          ) : null}
        </div>
      </div>
    </footer>
  )
}
