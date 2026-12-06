import { Nouvelle } from '@/components/tableau/Nouvelle'
import { type Locale, getMessages } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import { lireTableau, type ProjetVue } from '@/lib/projets/tableau'

interface Vue {
  id: string
  nom: string
  nouvelles: NouvelleFil[]
}

function Liste({ vue, projets, locale, defaut }: { vue: Vue; projets: readonly ProjetVue[]; locale: Locale; defaut: boolean }) {
  const t = getMessages(locale).nouvelles
  return (
    <section id={vue.id} className={defaut ? 'vue-filtre vue-defaut' : 'vue-filtre'} aria-labelledby={`${vue.id}-titre`}>
      <h2 id={`${vue.id}-titre`} className="vue-titre">
        {vue.nom}
      </h2>
      {vue.nouvelles.length ? (
        <ol className="fil fil-complet" role="list">
          {vue.nouvelles.map((n, i) => (
            <li key={`${n.date}-${n.ordre}-${i}`}>
              <Nouvelle n={n} projets={projets} locale={locale} />
            </li>
          ))}
        </ol>
      ) : (
        <p className="note">{t.aucune}</p>
      )}
    </section>
  )
}

// Toutes les nouvelles. Le filtre par projet marche sans JavaScript : chaque vue est une ancre (:target) ;
// sans ancre, c'est la vue « Tout » qui s'affiche.
export function PageNouvelles({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const t = m.nouvelles
  const tableau = lireTableau()
  const vues: Vue[] = [
    { id: 'tout', nom: t.tout, nouvelles: tableau.fil },
    ...tableau.projets.map((v) => ({
      id: `fil-${v.projet.slug}`,
      nom: v.projet.titre[locale],
      nouvelles: tableau.fil.filter((n) => n.projet === v.projet.slug),
    })),
    { id: 'fil-site', nom: m.nouvelle.site, nouvelles: tableau.fil.filter((n) => n.projet === null) },
  ]
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{t.titre}</h1>
          <p className="intro">{t.intro}</p>
        </div>
      </header>
      <div className="wrap page-corps">
        <nav className="filtres" aria-label={t.filtre}>
          <p className="filtres-libelle" aria-hidden="true">
            {t.filtre}
          </p>
          <ul role="list">
            {vues.map((v) => (
              <li key={v.id}>
                <a href={`#${v.id}`}>
                  {v.nom} <span className="filtres-nombre">{v.nouvelles.length}</span>
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="vues">
          {vues.map((v, i) => (
            <Liste key={v.id} vue={v} projets={tableau.projets} locale={locale} defaut={i === 0} />
          ))}
        </div>
      </div>
    </main>
  )
}
