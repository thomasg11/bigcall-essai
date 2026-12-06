import type { CSSProperties } from 'react'
import { type Locale, getMessages } from '@/lib/i18n'

interface ApprisProps {
  locale: Locale
}

// Chiffres de la cinquième expérience sur l'eau (zone A) : ils ne viennent pas d'une charte, mais du
// journal du projet (docs-brain/journal/2026-12-04.md, « 138 au total, de 81 à 83 dans le pire épisode »).
const TOTAL = { avant: 138, apres: 138 }
const PIRE = { avant: 81, apres: 83 }
// Chaque ligne montre une fenêtre de vingt unités autour de ses valeurs : même échelle, une graduation par unité.
const ETENDUE = 20

const LARGEUR = 520
const MARGE = 16
const BASE = 34
const PAS = (LARGEUR - 2 * MARGE) / ETENDUE

interface LigneProps {
  libelle: string
  avant: number
  apres: number
  ecart: string
  mots: { avant: string; apres: string }
}

function Echelle({ avant, apres }: { avant: number; apres: number }) {
  const debut = Math.floor((avant + apres) / 2 / 5) * 5 - 10
  const x = (v: number): number => MARGE + (v - debut) * PAS
  const unites = Array.from({ length: ETENDUE + 1 }, (_, i) => debut + i)
  return (
    <svg viewBox={`0 0 ${LARGEUR} 64`} className="echelle-svg" aria-hidden="true">
      <line className="regle" x1={MARGE} x2={LARGEUR - MARGE} y1={BASE} y2={BASE} />
      {unites.map((v) => (
        <g key={v}>
          <line className={v % 5 === 0 ? 'graduation graduation-forte' : 'graduation'} x1={x(v)} x2={x(v)} y1={BASE} y2={BASE + (v % 5 === 0 ? 10 : 5)} />
          {v % 5 === 0 ? (
            <text className="echelle-chiffre" x={x(v)} y={BASE + 24} textAnchor="middle">
              {v}
            </text>
          ) : null}
        </g>
      ))}
      {apres !== avant ? <line className="echelle-ecart" x1={x(avant)} x2={x(apres)} y1={BASE} y2={BASE} /> : null}
      <line className="echelle-avant" x1={x(avant)} x2={x(avant)} y1={BASE - 16} y2={BASE} />
      <g className="aiguille" style={{ '--depart': `${x(avant) - x(apres)}px` } as CSSProperties}>
        <path d={`M${x(apres)} ${BASE - 2} l-6 -12 h12 z`} />
        <line x1={x(apres)} x2={x(apres)} y1={BASE - 2} y2={BASE + 12} />
      </g>
    </svg>
  )
}

function Ligne({ libelle, avant, apres, ecart, mots }: LigneProps) {
  return (
    <div className={`comparaison-ligne${apres > avant ? ' comparaison-pire' : ''}`}>
      <dt>{libelle}</dt>
      <dd>
        <p className="releve">
          <span className="releve-avant">
            <span className="sr-only">{mots.avant} </span>
            {avant}
          </span>
          <span className="fleche" aria-hidden="true">
            →
          </span>
          <span className="releve-apres">
            <span className="sr-only">{mots.apres} </span>
            {apres}
          </span>
          <span className="releve-ecart">{ecart}</span>
        </p>
        <Echelle avant={avant} apres={apres} />
      </dd>
    </div>
  )
}

// Ce qu'on a appris : le total reste à 138, le pire épisode passe de 81 à 83. Deux règles graduées à la même
// échelle ; l'aiguille glisse de l'ancienne valeur à la nouvelle.
export function Appris({ locale }: ApprisProps) {
  const a = getMessages(locale).appris
  const mots = { avant: a.avant, apres: a.apres }
  return (
    <section id="appris" className="section" aria-labelledby="appris-titre">
      <div className="wrap appris-grille">
        <div className="appris-texte">
          <h2 id="appris-titre">{a.titre}</h2>
          <p>{a.bilan}</p>
          <p className="appris-lecon">{a.lecon}</p>
          <p>{a.explication}</p>
        </div>
        <figure className="comparaison" data-graphique="" aria-labelledby="comparaison-titre" aria-describedby="comparaison-resume">
          <figcaption id="comparaison-titre" className="graphique-titre">
            {a.figureTitre}
          </figcaption>
          <p id="comparaison-resume" className="sr-only">
            {a.grapheResume}
          </p>
          <dl>
            <Ligne libelle={a.total} {...TOTAL} ecart={a.egal} mots={mots} />
            <Ligne libelle={a.pire} {...PIRE} ecart={a.hausse} mots={mots} />
          </dl>
          <p className="note">{a.echelle}</p>
          <p className="note">{a.source}</p>
        </figure>
      </div>
    </section>
  )
}
