import { fill, type Locale, type Messages } from '@/lib/i18n'
import type { DefiResultats as Defi } from '@/lib/resultats/valider.mjs'
import { brut } from '@/lib/resultats/texte'
import { CharteBloc } from './CharteBloc'
import { Cote } from './Cote'
import { VerdictCarte } from './VerdictCarte'

interface DefiResultatsProps {
  defi: Defi
  m: Messages
  locale: Locale
  // Sur la page d'un projet : un titre de section à la place du nom du défi.
  titre?: string
}

export function titreDuDefi(defi: Defi, m: Messages): string {
  return (m.defis.titres as Readonly<Record<string, string>>)[defi.nom] ?? defi.charte.titre ?? brut(defi.nom)
}

// L'état du défi. Un défi épuisé n'est jamais dit « ouvert aux soumissions ».
function Etiquettes({ defi, m }: { defi: Defi; m: Messages }) {
  const e = m.results.etat
  return (
    <ul className="etiquettes" role="list">
      {defi.epuise ? (
        <li className="tag tag-wait">{e.epuise}</li>
      ) : (
        <li className={`tag ${defi.ouvert ? 'tag-open' : ''}`}>{defi.ouvert ? e.ouvert : e.ferme}</li>
      )}
      {defi.charte.signeePar ? null : <li className="tag tag-wait">{e.nonSignee}</li>}
    </ul>
  )
}

function SansVerdict({ defi, m }: { defi: Defi; m: Messages }) {
  const v = m.results.verdicts
  const pourquoi = defi.epuise
    ? v.pourquoiEpuise
    : defi.ouvert
      ? v.pourquoiOuvert
      : defi.charte.signeePar
        ? v.pourquoiFerme
        : v.pourquoiNonSignee
  return (
    <div className="sans-verdict">
      <p>
        <strong>{v.aucun}</strong>
      </p>
      <p>{pourquoi}</p>
    </div>
  )
}

export function DefiResultats({ defi, m, locale, titre }: DefiResultatsProps) {
  const id = `defi-${defi.nom}`
  const n = defi.verdicts.length
  return (
    <section id={id} className="section resultats-defi" aria-labelledby={`${id}-titre`}>
      <div className="wrap">
        <h2 id={`${id}-titre`}>{titre ?? titreDuDefi(defi, m)}</h2>
        <Etiquettes defi={defi} m={m} />
        {defi.epuise ? (
          <p className="epuise" role="status">
            {m.results.epuiseTexte}
          </p>
        ) : null}
        <div className="resultats-colonnes">
          <CharteBloc charte={defi.charte} m={m} />
          <Cote defi={defi} m={m} locale={locale} />
        </div>
        <div className="verdicts-tete">
          <h3>{fill(m.results.verdicts.titre, { n: String(n) })}</h3>
          {n > 1 ? <p className="note">{m.results.verdicts.ordre}</p> : null}
        </div>
        {n ? (
          <div className="verdicts">
            {defi.verdicts.map((v) => (
              <VerdictCarte key={v.empreinte} v={v} m={m} locale={locale} />
            ))}
          </div>
        ) : (
          <SansVerdict defi={defi} m={m} />
        )}
      </div>
    </section>
  )
}
