import { Projets } from '@/components/Defis'
import { Rejoindre } from '@/components/Rejoindre'
import { type Locale, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'

// /fr/projets/ et /en/projects/ : les mêmes cartes que sur l'accueil.
export function PageProjets({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const tableau = lireTableau()
  return (
    <>
      <main id="contenu" tabIndex={-1} data-inertable="">
        <header className="page-tete">
          <div className="wrap">
            <h1>{m.projets.titre}</h1>
            <p className="intro">{m.accueil.projetsIntro}</p>
          </div>
        </header>
        <Projets locale={locale} tableau={tableau} titre={false} />
      </main>
      {tableau.projets.map((vue) => (
        <Rejoindre key={vue.projet.slug} vue={vue} locale={locale} />
      ))}
    </>
  )
}
