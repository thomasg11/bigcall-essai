import type { Locale, Messages } from '@/lib/i18n'
import type { Verdict } from '@/lib/resultats/valider.mjs'
import { dateLisible } from '@/lib/resultats/texte'
import { Auteur } from './Auteur'
import { Empreinte } from './Empreinte'
import { EtageCacheBloc, EtagePublicBloc, EtageReserveBloc } from './Etages'
import { Gabarit } from './Gabarit'

interface VerdictCarteProps {
  v: Verdict
  m: Messages
  locale: Locale
}

// Un verdict : jamais « gagnante » ni « retenue ». Une règle promue est conforme à la charte, à soumettre au vote.
export function VerdictCarte({ v, m, locale }: VerdictCarteProps) {
  const r = m.results
  const conforme = v.statut === 'promue'
  const id = `verdict-${v.empreinte.slice(0, 12)}`
  return (
    <article className={`verdict ${conforme ? 'verdict-conforme' : 'verdict-non-conforme'}`} aria-labelledby={`${id}-titre`}>
      <header className="verdict-tete">
        <h4 id={`${id}-titre`}>{r.statut[v.statut]}</h4>
        <p className="verdict-meta">
          <Gabarit
            texte={r.meta.auteur}
            valeurs={{
              auteur: <Auteur nom={v.auteur} />,
              date: <time dateTime={v.quand}>{dateLisible(v.quand, locale, m)}</time>,
            }}
          />{' '}
          <Gabarit
            texte={v.reference.temoin || !v.reference.empreinte ? r.meta.faceTemoin : r.meta.faceRegle}
            valeurs={{
              empreinte: <Empreinte valeur={v.empreinte} />,
              reference: v.reference.empreinte ? <Empreinte valeur={v.reference.empreinte} /> : null,
            }}
          />
        </p>
      </header>
      {v.reproductible ? null : (
        <div className="non-reproductible" role="note">
          <p>
            <strong>{r.nonReproductible.titre}</strong>
          </p>
          <p className="note">{r.nonReproductible.note}</p>
        </div>
      )}
      {v.public ? <EtagePublicBloc p={v.public} lecture={v.lecture} m={m} id={id} /> : null}
      <EtageCacheBloc c={v.cache} m={m} />
      <EtageReserveBloc r={v.reserve} m={m} />
    </article>
  )
}
