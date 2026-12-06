import { Defilant } from '@/components/soutiens/Defilant'
import { VueSoutiensListe } from '@/components/soutiens/ListeSoutiens'
import { Soutenir } from '@/components/soutiens/Soutenir'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'

const VUES = [
  { vue: 'derniers', id: 'derniers' },
  { vue: 'grands', id: 'plus-grands' },
] as const

// Soutiens : le bandeau, la liste (deux tris sans JavaScript), l'encart Soutenir et ce qu'un soutien ne
// donne pas. Tout vient de projets/soutiens.json, vide aujourd'hui : la page le dit, sans rien de factice.
export function PageSoutiens({ locale }: { locale: Locale }) {
  const t = getMessages(locale).soutiensPage
  const { soutiens, personnes } = lireTableau()
  const contributeurs = new Set(personnes.map((p) => p.compte))
  const n = soutiens.length
  const nombre = fill(n === 0 ? t.nombre.zero : n === 1 ? t.nombre.un : t.nombre.plusieurs, { n: String(n) })
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{t.titre}</h1>
          <p className="intro">{fill(t.intro)}</p>
        </div>
      </header>
      <Defilant soutiens={soutiens} locale={locale} versSoutenir="#soutenir" id="bandeau-soutiens" />
      <div className="wrap soutiens-grille">
        <section className="soutiens-colonne" aria-labelledby="soutiens-liste">
          <h2 id="soutiens-liste">{t.listeTitre}</h2>
          <p className="soutiens-nombre">{nombre}</p>
          {n === 0 ? (
            <p className="note">{t.listeVide}</p>
          ) : (
            <>
              <nav className="filtres" aria-label={t.vuesLabel}>
                <p className="filtres-libelle" aria-hidden="true">
                  {t.vuesLabel}
                </p>
                <ul role="list">
                  {VUES.map((v) => (
                    <li key={v.id}>
                      <a href={`#${v.id}`}>{t.vues[v.vue]}</a>
                    </li>
                  ))}
                </ul>
              </nav>
              <div className="vues">
                {VUES.map((v, i) => (
                  <VueSoutiensListe key={v.id} vue={v.vue} id={v.id} defaut={i === 0} soutiens={soutiens} contributeurs={contributeurs} locale={locale} />
                ))}
              </div>
            </>
          )}
          <section className="soutiens-regle" aria-labelledby="sans-avantage">
            <h2 id="sans-avantage">{t.sansAvantageTitre}</h2>
            <p>{t.sansAvantage}</p>
          </section>
        </section>
        <Soutenir locale={locale} />
      </div>
    </main>
  )
}
