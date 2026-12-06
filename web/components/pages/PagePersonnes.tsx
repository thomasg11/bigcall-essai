import { PersonneFiche } from '@/components/tableau/PersonneFiche'
import { type Locale, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'

// Toutes les personnes, par ordre d'arrivée. Pas de classement, pas de points.
export function PagePersonnes({ locale }: { locale: Locale }) {
  const t = getMessages(locale).personnes
  const tableau = lireTableau()
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{t.titre}</h1>
          <p className="intro">{t.intro}</p>
        </div>
      </header>
      <div className="wrap page-corps">
        <ul className="personnes personnes-page" role="list">
          {tableau.personnes.map((p) => (
            <li key={p.compte}>
              <PersonneFiche p={p} projets={tableau.projets} locale={locale} niveau="h2" avecActivite />
            </li>
          ))}
        </ul>
      </div>
    </main>
  )
}
