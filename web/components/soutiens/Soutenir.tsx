import { type Locale, fill, getMessages } from '@/lib/i18n'
import { LIEN_SOUTIEN, PALIERS_SOUTIEN } from '@/lib/site'
import { montantLisible } from './ListeSoutiens'

const NATURES = ['hebergement', 'verification'] as const

// L'encart « Soutenir ». Pas de formulaire ni de champ de paiement : quand LIEN_SOUTIEN existera, ce sera
// un simple lien sortant vers le service choisi. Aujourd'hui il vaut null : l'encart dit que ce n'est pas
// ouvert et à quoi le soutien servira. Les montants suggérés n'apparaissent que s'ils sont configurés.
export function Soutenir({ locale }: { locale: Locale }) {
  const t = getMessages(locale).soutiensPage
  const e = t.encart
  const paliers = LIEN_SOUTIEN ? PALIERS_SOUTIEN.map((p) => montantLisible(p.montant, p.devise, locale)) : []
  return (
    <aside id="soutenir" className="soutenir" aria-labelledby="soutenir-titre">
      <h2 id="soutenir-titre">{e.titre}</h2>
      {LIEN_SOUTIEN ? (
        <>
          {paliers.length ? <p>{fill(e.paliers, { liste: paliers.join(', ') })}</p> : null}
          <p className="note">{fill(e.ouvert)}</p>
          <a className="bouton bouton-plein" href={LIEN_SOUTIEN} rel="noopener">
            {fill(e.bouton)}
          </a>
        </>
      ) : (
        <p>{e.ferme}</p>
      )}
      <h3 className="soutenir-sous-titre">{e.serviraTitre}</h3>
      <dl className="natures">
        {NATURES.map((n) => (
          <div key={n}>
            <dt>{t.natures[n].titre}</dt>
            <dd>{t.natures[n].texte}</dd>
          </div>
        ))}
      </dl>
    </aside>
  )
}
