import { fill, type Messages } from '@/lib/i18n'
import type { CaseBilan, Lecture, LigneBilan } from '@/lib/resultats/valider.mjs'
import { brut, mesure, nomCharte, nombre, signe, zone } from '@/lib/resultats/texte'

// Le bilan public, tel que moteur/page.py l'a lu. La page ne juge rien elle-même : « mieux » ou
// « pire » n'apparaît que si la case porte un « sens », c'est-à-dire là où l'admission juge
// (garde-fou de zone : chaque zone ; garde-fou de total : la ligne « total des zones » ; objectif : le
// pire épisode). Les autres écarts sont donnés sans qualificatif.

type Sens = NonNullable<CaseBilan['sens']>

const qualifie = (sens: CaseBilan['sens']): sens is 'mieux' | 'pire' => sens === 'mieux' || sens === 'pire'

function Ecart({ c, m }: { c: CaseBilan; m: Messages }) {
  if (c.ecart === null) return null
  const mot = c.sens ? ` ${(m.results.sens as Record<Sens, string>)[c.sens]}` : ''
  return (
    <span className="ecart">
      {signe(c.ecart)}
      {mot}
    </span>
  )
}

function Cellule({ c, m }: { c: CaseBilan; m: Messages }) {
  return (
    <td className={qualifie(c.sens) ? `case-${c.sens}` : undefined}>
      <span className="valeurs">
        {nombre(c.reference, m)} → {nombre(c.candidat, m)}
      </span>
      <Ecart c={c} m={m} />
    </td>
  )
}

function EnteteDeLigne({ ligne, m }: { ligne: LigneBilan; m: Messages }) {
  const lieu = ligne.total || ligne.zone === null ? m.results.lieux.total : zone(ligne.zone, m)
  const juges = ligne.gardeFous.map((g) => fill(m.results.bilan.cite, { nom: nomCharte(g, m) })).join(', ')
  return (
    <th scope="row" className={ligne.total ? 'ligne-total' : undefined}>
      <span className="ligne-mesure">{mesure(ligne.mesure, m)}</span>
      <span className="ligne-zone">{lieu}</span>
      {juges ? <span className="ligne-juge">{fill(m.results.bilan.juge, { noms: juges })}</span> : null}
    </th>
  )
}

export function ObjectifLu({ lecture, m }: { lecture: Lecture; m: Messages }) {
  const o = lecture.objectif
  if (!o) return null
  return (
    <p className="objectif-lu">
      <span>{fill(m.results.objectifLu, { mesure: mesure(o.mesure, m), zone: zone(o.zone, m) })}</span>{' '}
      <span className={`pastille${qualifie(o.sens) ? ` case-${o.sens}` : ''}`}>
        {fill(m.results.objectifValeurs, { reference: nombre(o.reference, m), candidat: nombre(o.candidat, m) })}
        {o.ecart === null ? null : (
          <>
            {' ('}
            <Ecart c={o} m={m} />
            {')'}
          </>
        )}
      </span>
    </p>
  )
}

interface BilanProps {
  lecture: Lecture
  aCandidat: boolean
  m: Messages
  id: string
}

export function Bilan({ lecture, aCandidat, m, id }: BilanProps) {
  const b = m.results.bilan
  return (
    <figure className="bilan" aria-labelledby={`${id}-legende`}>
      <figcaption id={`${id}-legende`}>
        <strong>{b.titre}</strong> {aCandidat ? b.legende : b.sansCandidat}
      </figcaption>
      <p className="indice-defile" aria-hidden="true">
        {b.indice}
      </p>
      {/* Le tableau défile dans son propre cadre : la page ne déborde jamais. Cadre focalisable au clavier. */}
      <div className="defile" tabIndex={0} role="region" aria-label={b.region}>
        <table>
          <thead>
            <tr>
              <th scope="col">{b.entete}</th>
              {lecture.scenarios.map((s) => (
                <th scope="col" key={s}>
                  {brut(s)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lecture.lignes.map((ligne) => (
              <tr key={`${ligne.mesure}:${ligne.zone ?? 'total'}`}>
                <EnteteDeLigne ligne={ligne} m={m} />
                {ligne.cases.map((c, i) => (
                  <Cellule key={lecture.scenarios[i]} c={c} m={m} />
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  )
}
