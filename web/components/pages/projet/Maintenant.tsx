import { SurCeProjet, participantsDe } from '@/components/moi/SurCeProjet'
import { consigneId } from '@/components/ConsignePanels'
import { rejoindreId } from '@/components/Rejoindre'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { actionsProjet } from '@/lib/projets/page.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { fluxPath } from '@/lib/routes'
import { DEPOT_PUBLIC } from '@/lib/depot'
import { BASE_PATH } from '@/lib/site'

// « Ce que tu peux faire maintenant » : trois actions réelles, dont le texte suit l'état du projet lu dans
// les données (dépôt public ou non, charte signée, défi ouvert).
export function Maintenant({ vue, locale }: { vue: ProjetVue; locale: Locale }) {
  const a = getMessages(locale).projetPage.actions
  const { projet, charte } = vue
  const titre = projet.titre[locale]
  const actions = actionsProjet({
    charte: charte ? { signee: charte.signeePar !== null, ouvert: charte.ouvert } : null,
    depot: DEPOT_PUBLIC,
  })
  return (
    <section className="section pj-maintenant" aria-labelledby="maintenant-titre">
      <div className="wrap">
        <h2 id="maintenant-titre">{a.titre}</h2>
        <ol className="gestes" role="list">
          {actions.map((action) => {
            if (action.cle === 'agent') {
              return (
                <li key="agent" className="geste">
                  <h3>{a.agent.titre}</h3>
                  <p>{a.agent[action.etat === 'disponible' ? 'disponible' : action.etat === 'apercu' ? 'apercu' : 'absent']}</p>
                  {charte ? (
                    <a id={`ouvrir-${consigneId(charte.defi)}`} className="bouton bouton-ligne" href={`#${consigneId(charte.defi)}`} aria-haspopup="dialog">
                      {a.agent.bouton}
                    </a>
                  ) : null}
                </li>
              )
            }
            if (action.cle === 'suivre') {
              return (
                <li key="suivre" className="geste">
                  <h3>{a.suivre.titre}</h3>
                  <p>{a.suivre.texte}</p>
                  <a href={`${BASE_PATH}${fluxPath(locale, projet.slug)}`} type="application/atom+xml">
                    {fill(a.suivre.lien, { projet: titre })}
                  </a>
                </li>
              )
            }
            return (
              <li key="rejoindre" className="geste" data-participants={participantsDe(projet)}>
                <h3>{a.rejoindre.titre}</h3>
                <p className="si-pas-moi">{action.raison ? a.rejoindre.raisons[action.raison] : a.rejoindre.disponible}</p>
                <SurCeProjet projet={projet} locale={locale} className="bouton bouton-ligne" />
                <a className="bouton bouton-ligne si-pas-moi" href={`#${rejoindreId(projet.slug)}`} aria-haspopup="dialog">
                  {a.rejoindre.bouton}
                </a>
              </li>
            )
          })}
        </ol>
      </div>
    </section>
  )
}
