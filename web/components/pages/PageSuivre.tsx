import { originePublique } from '@/lib/flux/flux'
import { type Locale, fill, getMessages, otherLocale } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'
import { fluxPath } from '@/lib/routes'
import { BASE_PATH } from '@/lib/site'

// Suivre : les flux Atom générés à la construction (un par langue, un par projet). Ce sont des fichiers, pas
// des pages : liens <a> simples, adresse complète affichée pour la copier dans un lecteur de flux.
function Flux({ titre, chemin }: { titre: string; chemin: string }) {
  const href = `${BASE_PATH}${chemin}`
  return (
    <li className="flux">
      <a href={href} type="application/atom+xml">
        {titre}
      </a>
      <code className="flux-adresse">{`${originePublique()}${href}`}</code>
    </li>
  )
}

export function PageSuivre({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const s = m.suivre
  const autre = otherLocale(locale)
  const { projets } = lireTableau()
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{s.titre}</h1>
          <p className="intro">{s.intro}</p>
        </div>
      </header>
      <div className="wrap page-corps suivre">
        <section aria-labelledby="flux-site">
          <h2 id="flux-site">{s.siteTitre}</h2>
          <ul className="flux-liste" role="list">
            <Flux titre={fill(s.fluxSiteTitre)} chemin={fluxPath(locale)} />
            <Flux titre={`${s.autreLangue} (${autre.toUpperCase()})`} chemin={fluxPath(autre)} />
          </ul>
        </section>
        <section aria-labelledby="flux-projets">
          <h2 id="flux-projets">{s.projetsTitre}</h2>
          <ul className="flux-liste" role="list">
            {projets.map((v) => (
              <Flux key={v.projet.slug} titre={v.projet.titre[locale]} chemin={fluxPath(locale, v.projet.slug)} />
            ))}
          </ul>
        </section>
        {originePublique() ? null : <p className="note">{s.relatifs}</p>}
      </div>
    </main>
  )
}
