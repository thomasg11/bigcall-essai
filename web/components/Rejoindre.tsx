import { type Depot, lienRejoindre, lienSoumettre } from '@/lib/construction.mjs'
import { DEPOT } from '@/lib/depot'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { actionsProjet } from '@/lib/projets/page.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { ancre, projetPath } from '@/lib/routes'
import { Panneau } from './Panneau'

export const rejoindreId = (slug: string): string => `rejoindre-${slug}`

interface RejoindreProps {
  vue: ProjetVue
  locale: Locale
}

// Ce que le panneau annonce. Sans dépôt public (BIGCALL_DEPOT absente) : l'inscription n'est pas ouverte,
// le texte d'avant. Avec un dépôt : le formulaire GitHub si le défi est ouvert, sinon ce qui manque.
function Annonce({ vue, locale, depot }: RejoindreProps & { depot: Depot | null }) {
  const m = getMessages(locale)
  const r = m.rejoindre
  if (!depot) {
    return (
      <>
        <p className="panneau-annonce">{r.pasEncore}</p>
        <p className="panneau-texte">{r.comment}</p>
      </>
    )
  }
  const { charte } = vue
  const [, , action] = actionsProjet({ charte: charte ? { signee: charte.signeePar !== null, ouvert: charte.ouvert } : null, depot: depot.chemin })
  if (action.raison) return <p className="panneau-annonce">{m.projetPage.actions.rejoindre.raisons[action.raison]}</p>
  return (
    <>
      <p className="panneau-annonce">{r.ouvert}</p>
      <ul className="panneau-liens" role="list">
        <li>
          <a href={lienRejoindre(depot, vue.projet.slug)} rel="noopener">
            {r.formulaire}
          </a>
        </li>
        <li>
          <a href={lienSoumettre(depot)} rel="noopener">
            {r.soumettre}
          </a>
        </li>
      </ul>
    </>
  )
}

// « Rejoindre » : le panneau dit honnêtement où en est l'inscription et ce qu'on peut déjà faire. Le seul
// formulaire est celui de GitHub, quand le dépôt est public et le défi ouvert.
export function Rejoindre({ vue, locale }: RejoindreProps) {
  const r = getMessages(locale).rejoindre
  const { projet } = vue
  const id = rejoindreId(projet.slug)
  const page = projetPath(locale, projet.slug)
  return (
    <Panneau id={id} retour={`#ouvrir-${id}`} titre={fill(r.titre, { projet: projet.titre[locale] })} fermer={r.fermer} fermerAide={r.fermerAide}>
      <Annonce vue={vue} locale={locale} depot={DEPOT} />
      {vue.charte ? (
        <>
          <h3>{r.dejaTitre}</h3>
          <ul className="panneau-liens" role="list">
            <li>
              <a href={ancre(page, 'charte')}>{r.lireCharte}</a>
            </li>
            <li>
              <a href={ancre(page, 'agent')}>{r.preparer}</a>
            </li>
          </ul>
        </>
      ) : null}
    </Panneau>
  )
}
