import { fill, type Messages } from '@/lib/i18n'
import type { CharteResultats } from '@/lib/resultats/valider.mjs'
import { brut, mesure, nomCharte, zone } from '@/lib/resultats/texte'

interface CharteBlocProps {
  charte: CharteResultats
  m: Messages
}

function objectifEnClair(charte: CharteResultats, m: Messages): string {
  const o = charte.objectif
  const c = m.results.charte
  if (!o) return c.nonPrecise
  const valeurs = { mesure: mesure(o.mesure, m), zone: zone(o.zone, m) }
  if (o.agregat === 'pire_episode' && o.sens === 'moins') return fill(c.objectifPire, valeurs)
  return fill(c.objectifAutre, { ...valeurs, sens: brut(o.sens), agregat: brut(o.agregat) })
}

// La charte en clair : objectif, ordre de priorité, garde-fous et ce qu'on refuse.
export function CharteBloc({ charte, m }: CharteBlocProps) {
  const c = m.results.charte
  return (
    <section className="charte-bloc">
      <h3>{c.titre}</h3>
      <p className="note">
        {fill(c.version, { version: charte.version })}{' '}
        {charte.signeePar ? fill(c.signee, { qui: charte.signeePar }) : c.nonSignee}
      </p>
      <dl>
        <div>
          <dt>{c.objectif}</dt>
          <dd>{objectifEnClair(charte, m)}</dd>
        </div>
        {charte.priorites.length > 0 ? (
          <div>
            <dt>{c.priorites}</dt>
            <dd>
              <ol>
                {charte.priorites.map((p) => (
                  <li key={p}>{nomCharte(p, m)}</li>
                ))}
              </ol>
            </dd>
          </div>
        ) : null}
        <div>
          <dt>{c.gardeFous}</dt>
          <dd>
            <ul>
              {charte.gardeFous.map((g) => (
                <li key={g.nom}>
                  <strong>{nomCharte(g.nom, m)}</strong>,{' '}
                  {fill(c.gardeFou, {
                    mesure: mesure(g.mesure, m),
                    portee: g.portee === 'total' ? c.porteeTotal : c.porteeZone,
                  })}
                </li>
              ))}
            </ul>
          </dd>
        </div>
        {charte.refus ? (
          <div>
            <dt>{c.refus}</dt>
            {/* La phrase est écrite dans la charte, en français. */}
            <dd className="refus" lang="fr">
              {charte.refus}
            </dd>
          </div>
        ) : null}
      </dl>
    </section>
  )
}
