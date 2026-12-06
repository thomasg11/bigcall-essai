import type { Messages } from '@/lib/i18n'
import { STATUTS, type DefiResultats } from '@/lib/resultats/valider.mjs'
import { Auteur } from './Auteur'
import { Empreinte } from './Empreinte'
import { Gabarit } from './Gabarit'

interface CoteProps {
  defi: DefiResultats
  m: Messages
  locale: string
}

type Libelles = Readonly<Record<string, string>>

// À côté de la charte : la référence à battre, les crédits, le compte des essais. Pas de classement :
// les auteurs sont dans l'ordre alphabétique.
export function Cote({ defi, m, locale }: CoteProps) {
  const r = m.results
  const auteurs = Object.entries(defi.credits).sort(([a], [b]) => a.localeCompare(b, locale))
  return (
    <div className="cote">
      <section>
        <h3>{r.reference.titre}</h3>
        <p>
          {defi.reference ? (
            <Gabarit texte={r.reference.regle} valeurs={{ empreinte: <Empreinte valeur={defi.reference} /> }} />
          ) : (
            r.reference.temoin
          )}
        </p>
      </section>
      <section>
        <h3>{r.credits.titre}</h3>
        {auteurs.length ? (
          <ul className="credits" role="list">
            {auteurs.map(([auteur, n]) => (
              <li key={auteur}>
                <Gabarit
                  texte={n > 1 ? r.credits.plusieurs : r.credits.un}
                  valeurs={{ auteur: <Auteur nom={auteur} />, n: String(n) }}
                />
              </li>
            ))}
          </ul>
        ) : (
          <p className="note">{r.credits.aucun}</p>
        )}
      </section>
      <section>
        <h3>{r.compteurs.titre}</h3>
        <dl className="compteurs-registre">
          {STATUTS.map((statut) => (
            <div key={statut}>
              <dt>{(r.compteurs as Libelles)[statut] ?? statut}</dt>
              <dd>{defi.compteurs[statut] ?? 0}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  )
}
