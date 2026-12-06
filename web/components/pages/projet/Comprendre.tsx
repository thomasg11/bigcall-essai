import { SurCeProjet, participantsDe } from '@/components/moi/SurCeProjet'
import Link from 'next/link'
import { etapeEnCours } from '@/components/Avancement'
import { Monogramme } from '@/components/Monogramme'
import { rejoindreId } from '@/components/Rejoindre'
import { Schema, aUnSchema } from '@/components/schemas/Schema'
import { titreNouvelle } from '@/components/tableau/Nouvelle'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { ETAPES } from '@/lib/projets/valider.mjs'
import { ancre, fluxPath, homePath, personnePath } from '@/lib/routes'
import { BASE_PATH } from '@/lib/site'

interface ComprendreProps {
  vue: ProjetVue
  projets: readonly ProjetVue[]
  derniere: NouvelleFil | undefined
  locale: Locale
}

type Formes = { zero: string; un: string; plusieurs: string }
const pluriel = (f: Formes, n: number): string => fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

// Le premier écran : le nom, le problème en une phrase, le schéma vivant, les deux actions, puis trois
// repères calculés (l'étape, les personnes, la dernière décision).
export function Comprendre({ vue, projets, derniere, locale }: ComprendreProps) {
  const m = getMessages(locale)
  const t = m.projetPage
  const { projet, etapes } = vue
  const enCours = etapeEnCours(etapes, projet, locale)
  return (
    <header className="pj-tete">
      <div className={aUnSchema(projet.slug) ? 'wrap pj-grille' : 'wrap pj-grille pj-sans-schema'}>
        <div className="pj-texte">
          <nav aria-label={m.projet.filAriane} className="ariane">
            <ol role="list">
              <li>
                <a href={ancre(homePath(locale), 'projets')}>{m.nav.projets}</a>
              </li>
              <li aria-current="page">{projet.titre[locale]}</li>
            </ol>
          </nav>
          <h1 className="pj-titre">
            <span className="pj-nom">{projet.titre[locale]}</span>
            <span className="sr-only"> : </span>
            <span className="pj-probleme">{projet.probleme[locale]}</span>
          </h1>
          <div className="pj-actions" data-participants={participantsDe(projet)}>
            <a id={`ouvrir-${rejoindreId(projet.slug)}`} className="bouton bouton-plein si-pas-moi" href={`#${rejoindreId(projet.slug)}`} aria-haspopup="dialog">
              {m.carte.rejoindre}
            </a>
            <SurCeProjet projet={projet} locale={locale} className="bouton bouton-ligne" />
            <a className="bouton bouton-ligne" href={`${BASE_PATH}${fluxPath(locale, projet.slug)}`} type="application/atom+xml">
              {t.suivre}
            </a>
          </div>
        </div>
        <Schema slug={projet.slug} locale={locale} />
      </div>
      <div className="wrap">
        <dl className="pj-reperes" aria-label={t.reperesTitre}>
          <div>
            <dt>{t.etapeLabel}</dt>
            <dd>
              <span className="pj-repere-fort">{`${Math.min(etapes.courante + 1, ETAPES.length)}/${ETAPES.length}`}</span>
              <span className="pj-repere-signal">{enCours ?? m.etapes.terminees}</span>
            </dd>
          </div>
          <div>
            <dt>{t.personnesLabel}</dt>
            <dd>
              <span className="pj-repere-fort">{pluriel(m.carte.personnes, projet.participants.length)}</span>
              <span className="pj-monos">
                {projet.participants.map((x) => (
                  <Link key={x.compte} href={personnePath(locale, x.compte)} aria-label={`@${x.compte}`}>
                    <Monogramme compte={x.compte} taille={32} />
                  </Link>
                ))}
              </span>
            </dd>
          </div>
          <div>
            <dt>{t.decisionLabel}</dt>
            <dd>
              {derniere ? (
                <>
                  <a href="#decisions" className="pj-repere-lien">
                    {titreNouvelle(derniere, projets, locale)}
                  </a>
                  <time dateTime={derniere.date}>{dateCourte(derniere.date, locale)}</time>
                </>
              ) : (
                <span>{t.aucuneDecision}</span>
              )}
            </dd>
          </div>
        </dl>
      </div>
    </header>
  )
}
