import type { CSSProperties } from 'react'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import type { EtatEtapes } from '@/lib/projets/calculs.mjs'
import { ETAPES, type Etape, type Projet } from '@/lib/projets/valider.mjs'

interface AvancementProps {
  etapes: EtatEtapes
  projet: Projet
  locale: Locale
  id: string
  // Version détaillée (page du projet) : le nom de chaque étape sous la règle.
  detail?: boolean
}

// Un repère au centre de chacune des sept colonnes : les noms des étapes, en grille dessous, tombent pile.
const LARGEUR = 700
const INTERVALLE = LARGEUR / ETAPES.length
const MARGE = INTERVALLE / 2
const BASE = 26
const xEtape = (i: number): number => MARGE + i * INTERVALLE

// Le nom de l'étape en cours : la question en suspens si le projet en a une, sinon le nom « à faire ».
export function etapeEnCours(etapes: EtatEtapes, projet: Projet, locale: Locale): string | null {
  const e = getMessages(locale).etapes
  const etape: Etape | undefined = ETAPES[etapes.courante]
  if (!etape) return null
  if (projet.enSuspens?.etape === etape) return projet.enSuspens[locale]
  return e.courantes[etape]
}

function Regle({ courante }: { courante: number }) {
  const fin = Math.min(courante, ETAPES.length - 1)
  const mineures = Array.from({ length: (ETAPES.length - 1) * 4 }, (_, k) => MARGE + ((k % 4) + 1) * (INTERVALLE / 5) + Math.floor(k / 4) * INTERVALLE)
  return (
    <svg viewBox={`0 0 ${LARGEUR} 44`} className="jauge-svg" aria-hidden="true">
      <line className="regle" x1={MARGE} x2={LARGEUR - MARGE} y1={BASE} y2={BASE} />
      {mineures.map((x) => (
        <line key={x} className="graduation" x1={x} x2={x} y1={BASE} y2={BASE + 5} />
      ))}
      <line className="jauge-parcouru" x1={MARGE} x2={xEtape(fin)} y1={BASE} y2={BASE} />
      {ETAPES.map((etape, i) => (
        <line key={etape} className={i < courante ? 'repere repere-franchi' : 'repere'} x1={xEtape(i)} x2={xEtape(i)} y1={BASE - 9} y2={BASE + 11} />
      ))}
      {courante < ETAPES.length ? (
        // Deux groupes : l'extérieur porte l'oscillation au survol de la carte, l'intérieur l'entrée à
        // l'apparition. Chacun garde sa propre animation : l'une ne relance jamais l'autre.
        <g className="aiguille-sollicitee">
          <g className="aiguille" style={{ '--depart': `${-xEtape(courante) + MARGE}px` } as CSSProperties}>
            <path d={`M${xEtape(courante)} ${BASE - 4} l-7 -12 h14 z`} />
            <line x1={xEtape(courante)} x2={xEtape(courante)} y1={BASE - 4} y2={BASE + 11} />
          </g>
        </g>
      ) : null}
    </svg>
  )
}

// La jauge des étapes : une règle graduée, un repère par étape, l'aiguille sur l'étape en cours.
export function Avancement({ etapes, projet, locale, id, detail = false }: AvancementProps) {
  const e = getMessages(locale).etapes
  const enCours = etapeEnCours(etapes, projet, locale)
  const position = enCours
    ? fill(e.position, { n: String(etapes.courante + 1), total: String(ETAPES.length), etape: enCours })
    : e.terminees
  return (
    <figure className={`jauge${detail ? ' jauge-detail' : ''}`} data-graphique="" aria-labelledby={`${id}-titre`}>
      <figcaption id={`${id}-titre`} className={detail ? 'sr-only' : 'graphique-titre'}>
        {e.titre}
      </figcaption>
      <p className="jauge-position">{position}</p>
      <Regle courante={etapes.courante} />
      <ol className="jauge-etapes" role="list">
        {ETAPES.map((etape, i) => {
          const statut = i < etapes.courante ? e.franchie : i === etapes.courante ? e.enCours : e.aVenir
          return (
            <li key={etape} className={i === etapes.courante ? 'jauge-etape jauge-etape-courante' : i < etapes.courante ? 'jauge-etape jauge-etape-franchie' : 'jauge-etape'}>
              {/* L'étape en cours porte son libellé « à faire » (le même que sur la carte), pas son nom de fait accompli. */}
              <span className="jauge-etape-nom">{i === etapes.courante && enCours ? enCours : e.noms[etape]}</span>
              <span className="sr-only">, {statut}</span>
            </li>
          )
        })}
      </ol>
    </figure>
  )
}
