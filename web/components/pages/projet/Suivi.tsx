import Link from 'next/link'
import { Avancement } from '@/components/Avancement'
import { Nouvelle } from '@/components/tableau/Nouvelle'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import { manquePourSuivante } from '@/lib/projets/page.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'
import { Equipe } from './Equipe'

const DECISIONS_MONTREES = 3

interface SuiviProps {
  vue: ProjetVue
  projets: readonly ProjetVue[]
  fil: readonly NouvelleFil[]
  locale: Locale
}

// Suivre et vérifier : où on en est (jauge et ce qui manque), qui fait quoi, les dernières décisions.
export function Suivi({ vue, projets, fil, locale }: SuiviProps) {
  const t = getMessages(locale).projetPage
  const { projet, etapes } = vue
  const manque = manquePourSuivante(etapes, projet.enSuspens)
  const decisions = fil.filter((n) => n.projet === projet.slug && n.type === 'decision').slice(0, DECISIONS_MONTREES)
  return (
    <>
      <section className="section pj-ou" aria-labelledby="ou-titre">
        <div className="wrap pj-ou-grille">
          <div>
            <h2 id="ou-titre">{t.ouEnEst.titre}</h2>
            <p className="pj-manque">
              <svg className="pj-manque-signe" viewBox="0 0 14 12" width="14" height="12" aria-hidden="true">
                <path d="M1 1h12L7 11z" />
              </svg>
              {manque === null
                ? t.ouEnEst.fini
                : manque === 'suspens'
                  ? fill(t.ouEnEst.manque.suspens, { question: projet.enSuspens?.[locale] ?? '' })
                  : t.ouEnEst.manque[manque]}
            </p>
          </div>
          <Avancement etapes={etapes} projet={projet} locale={locale} id="jauge-projet" detail />
        </div>
      </section>
      <div className="section">
        <div className="wrap pj-qui-grille">
          <Equipe vue={vue} fil={fil} locale={locale} />
          <section id="decisions" aria-labelledby="decisions-titre">
          <h2 id="decisions-titre">{t.decisions.titre}</h2>
          {decisions.length ? (
            <ol className="fil fil-complet" role="list">
              {decisions.map((n, i) => (
                <li key={`${n.date}-${n.ordre}-${i}`}>
                  <Nouvelle n={n} projets={projets} locale={locale} sansProjet />
                </li>
              ))}
            </ol>
          ) : (
            <p className="note">{t.aucuneDecision}</p>
          )}
          <p className="suite">
            <Link href={`${sectionPath(locale, 'nouvelles')}#fil-${projet.slug}`}>{t.decisions.toutes}</Link>
          </p>
          </section>
        </div>
      </div>
    </>
  )
}
