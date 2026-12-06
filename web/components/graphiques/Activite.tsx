import type { CSSProperties } from 'react'
import { type Locale, fill, getMessages, jourCourt } from '@/lib/i18n'
import type { PointActivite } from '@/lib/projets/calculs.mjs'

interface ActiviteProps {
  points: PointActivite[] | null
  locale: Locale
  id: string
  titre?: string
  grand?: boolean
}

const LARGEUR = 300
const HAUTEUR = 56
const PAS = LARGEUR / 30
const BARRE = PAS - 3
const BASE = HAUTEUR - 8

function pluriel<T extends { zero: string; un: string; plusieurs: string }>(formes: T, n: number): string {
  return n === 0 ? formes.zero : n === 1 ? formes.un : formes.plusieurs
}

function Resume({ points, locale }: { points: PointActivite[]; locale: Locale }) {
  const a = getMessages(locale).activite
  const total = points.reduce((t, p) => t + p.n, 0)
  const pic = points.reduce((max, p) => (p.n > max.n ? p : max), points[0])
  return (
    <p className="activite-resume">
      {fill(pluriel(a.resume, total), { n: String(total) })}
      {total > 0 ? ` ${fill(a.pic, { date: jourCourt(pic.jour, locale), n: String(pic.n) })}` : null}
    </p>
  )
}

// Trente jours de commits, une barre par jour, sur une règle graduée chaque semaine. Le dernier jour (celui
// du relevé) est en couleur de signal. Les barres poussent à l'apparition ; le chiffre reste dans le texte.
export function Activite({ points, locale, id, titre, grand = false }: ActiviteProps) {
  const a = getMessages(locale).activite
  const nom = titre ?? a.titre
  if (!points) {
    return (
      <figure className="activite activite-indisponible">
        <figcaption className="graphique-titre">{nom}</figcaption>
        <p className="activite-resume">{a.indisponible}</p>
      </figure>
    )
  }
  const max = Math.max(1, ...points.map((p) => p.n))
  return (
    <figure className={`activite${grand ? ' activite-grande' : ''}`} data-graphique="" aria-labelledby={`${id}-titre`}>
      <figcaption id={`${id}-titre`} className="graphique-titre">
        {nom}
      </figcaption>
      <svg viewBox={`0 0 ${LARGEUR} ${HAUTEUR}`} className="activite-svg" role="img" aria-labelledby={`${id}-titre ${id}-texte`} preserveAspectRatio="none">
        <line className="regle" x1="0" x2={LARGEUR} y1={BASE + 0.5} y2={BASE + 0.5} />
        {points.map((p, i) => {
          const x = i * PAS + 1.5
          const hauteur = p.n === 0 ? 0 : Math.max(3, ((BASE - 4) * p.n) / max)
          const semaine = (points.length - 1 - i) % 7 === 0
          return (
            <g key={p.jour}>
              <line className={semaine ? 'graduation graduation-forte' : 'graduation'} x1={x + BARRE / 2} x2={x + BARRE / 2} y1={BASE + 1} y2={BASE + (semaine ? 7 : 4)} />
              {hauteur > 0 ? (
                <rect
                  className={i === points.length - 1 ? 'barre barre-signal' : 'barre'}
                  x={x}
                  y={BASE - hauteur}
                  width={BARRE}
                  height={hauteur}
                  style={{ '--rang': i } as CSSProperties}
                />
              ) : null}
            </g>
          )
        })}
      </svg>
      <p className="activite-axe" aria-hidden="true">
        <span>{jourCourt(points[0].jour, locale)}</span>
        <span>{jourCourt(points[points.length - 1].jour, locale)}</span>
      </p>
      <div id={`${id}-texte`}>
        <Resume points={points} locale={locale} />
      </div>
    </figure>
  )
}
