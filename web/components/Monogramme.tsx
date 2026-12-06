import Link from 'next/link'
import type { Locale } from '@/lib/i18n'
import { comptesSoutiens } from '@/lib/projets/soutiens.mjs'
import { lireTableau } from '@/lib/projets/tableau'
import { personnePath } from '@/lib/routes'
import { MarqueSoutien } from './soutiens/MarqueSoutien'

interface MonogrammeProps {
  compte: string
  taille?: number
}

const CRANS = Array.from({ length: 24 }, (_, i) => i)

// Les deux premières lettres du @compte dans un cadran gradué, dessiné ici : aucune image distante.
export function Monogramme({ compte, taille = 40 }: MonogrammeProps) {
  const lettres = compte.replace(/[^A-Za-z0-9]/g, '').slice(0, 2).toUpperCase()
  return (
    <svg className="monogramme" width={taille} height={taille} viewBox="0 0 40 40" aria-hidden="true">
      <circle className="monogramme-fond" cx="20" cy="20" r="19" />
      {CRANS.map((i) => (
        <line key={i} className="monogramme-cran" x1="20" y1="1.5" x2="20" y2={i % 6 === 0 ? 5 : 3.5} transform={`rotate(${i * 15} 20 20)`} />
      ))}
      <text x="20" y="20" dy="0.35em" textAnchor="middle" className="monogramme-lettres">
        {lettres}
      </text>
    </svg>
  )
}

// Un @compte. Avec la langue, c'est un lien vers la page de la personne (partout où un compte apparaît),
// suivi de la marque « soutien » si projets/soutiens.json le dit. Affichage seulement : rien ne trie là-dessus.
export function Arobase({ compte, locale }: { compte: string; locale?: Locale }) {
  if (!locale) return <span className="arobase">@{compte}</span>
  const soutient = comptesSoutiens(lireTableau().soutiens).has(compte)
  const lien = (
    <Link className="arobase arobase-lien" href={personnePath(locale, compte)}>
      @{compte}
    </Link>
  )
  if (!soutient) return lien
  return (
    <span className="arobase-avec-marque">
      {lien} <MarqueSoutien locale={locale} />
    </span>
  )
}
