import { DefiResultats, titreDuDefi } from '@/components/resultats/DefiResultats'
import { type Locale, getMessages } from '@/lib/i18n'
import { lireResultats } from '@/lib/resultats/lire'
import { ancre, homePath } from '@/lib/routes'

// L'ancienne page des résultats (/fr/resultats/, /en/results/) : gardée telle quelle, tous les défis à la suite.
// Les mêmes verdicts figurent aussi sur la page de chaque projet.
export function PageResultats({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const r = m.results
  // Lu à la construction. Fichier absent : l'état d'attente. Forme inattendue : la construction échoue.
  const lecture = lireResultats()
  const defis = lecture.etat === 'present' ? lecture.donnees.defis : []
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{r.titre}</h1>
          <p className="intro">{r.intro}</p>
          {defis.length > 1 ? (
            <nav aria-label={r.sommaire} className="sommaire">
              <ul role="list">
                {defis.map((d) => (
                  <li key={d.nom}>
                    <a href={`#defi-${d.nom}`}>{titreDuDefi(d, m)}</a>
                  </li>
                ))}
              </ul>
            </nav>
          ) : null}
        </div>
      </header>
      {lecture.etat === 'absent' || defis.length === 0 ? (
        <section className="section">
          <div className="wrap attente">
            <h2>{lecture.etat === 'absent' ? r.absentTitre : r.aucunDefi}</h2>
            {lecture.etat === 'absent' ? <p className="lead">{r.absentTexte}</p> : null}
            <p>
              <a className="bouton bouton-plein" href={ancre(homePath(locale), 'projets')}>
                {r.voirProjets}
              </a>
            </p>
          </div>
        </section>
      ) : (
        defis.map((d) => <DefiResultats key={d.nom} defi={d} m={m} locale={locale} />)
      )}
    </main>
  )
}
