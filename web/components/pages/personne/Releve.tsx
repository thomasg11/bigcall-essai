import type { CSSProperties } from 'react'
import { type Locale, dateCourte, getMessages } from '@/lib/i18n'
import { pluriel } from '@/components/menus/menusNav'
import type { PointActivite } from '@/lib/projets/calculs.mjs'

// Le relevé d'une personne : un trait par jour sur 90 jours, plus haut les jours où une entrée de journal
// porte son compte (décision, arrivée). Les commits ne sont pas comptés : l'auteur git n'est pas relié à
// un @compte. Équivalent texte : le total, sous le graphique.
const LARGEUR = 540
const HAUT = 56

export function Releve({ points, locale, id }: { points: readonly PointActivite[]; locale: Locale; id: string }) {
  const t = getMessages(locale).personnePage
  const total = points.reduce((s, p) => s + p.n, 0)
  const max = Math.max(1, ...points.map((p) => p.n))
  const pas = LARGEUR / points.length
  const premier = points[0]
  const dernier = points[points.length - 1]
  return (
    <figure className="releve-personne" data-graphique="" aria-labelledby={`${id}-titre`}>
      <figcaption id={`${id}-titre`} className="graphique-titre">
        {t.releveTitre}
      </figcaption>
      <svg viewBox={`0 0 ${LARGEUR} ${HAUT + 18}`} className="releve-svg" aria-hidden="true">
        <line className="regle" x1={0} x2={LARGEUR} y1={HAUT} y2={HAUT} />
        {points.map((p, i) => (
          <line
            key={p.jour}
            className={p.n > 0 ? 'releve-jour releve-jour-plein' : 'releve-jour'}
            x1={i * pas + pas / 2}
            x2={i * pas + pas / 2}
            y1={HAUT}
            y2={p.n > 0 ? HAUT - 10 - (p.n / max) * (HAUT - 14) : HAUT - 4}
            style={{ '--rang': i } as CSSProperties}
          />
        ))}
        {premier && dernier ? (
          <>
            <text x={0} y={HAUT + 16} className="axe-texte">
              {dateCourte(premier.jour, locale)}
            </text>
            <text x={LARGEUR} y={HAUT + 16} textAnchor="end" className="axe-texte">
              {dateCourte(dernier.jour, locale)}
            </text>
          </>
        ) : null}
      </svg>
      <p className="releve-texte">{pluriel(t.releveTexte, total)}</p>
      <p className="note">{t.releveNote}</p>
    </figure>
  )
}
