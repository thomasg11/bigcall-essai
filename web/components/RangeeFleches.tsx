'use client'

import { useEffect, useState } from 'react'

interface RangeeFlechesProps {
  cible: string
  precedent: string
  suivant: string
}

// Deux flèches pour faire défiler une rangée. Elles n'existent qu'avec JavaScript et seulement si la
// rangée déborde ; chacune est désactivée à son extrémité. Pas de défilement automatique, pas de boucle.
export function RangeeFleches({ cible, precedent, suivant }: RangeeFlechesProps) {
  const [etat, setEtat] = useState({ deborde: false, debut: true, fin: true })

  useEffect(() => {
    const rangee = document.getElementById(cible)
    if (!rangee) return
    const mesurer = (): void => {
      const max = rangee.scrollWidth - rangee.clientWidth
      setEtat({ deborde: max > 1, debut: rangee.scrollLeft <= 1, fin: rangee.scrollLeft >= max - 1 })
    }
    mesurer()
    const observateur = new ResizeObserver(mesurer)
    observateur.observe(rangee)
    rangee.addEventListener('scroll', mesurer, { passive: true })
    return () => {
      observateur.disconnect()
      rangee.removeEventListener('scroll', mesurer)
    }
  }, [cible])

  const defiler = (sens: 1 | -1): void => {
    const rangee = document.getElementById(cible)
    const carte = rangee?.querySelector('li')
    if (!rangee || !carte) return
    const pas = carte.getBoundingClientRect().width + parseFloat(getComputedStyle(rangee).columnGap || '0')
    const doux = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    rangee.scrollBy({ left: sens * pas, behavior: doux ? 'smooth' : 'auto' })
  }

  if (!etat.deborde) return null
  return (
    <div className="rangee-fleches">
      <button type="button" className="rangee-fleche" aria-controls={cible} aria-label={precedent} disabled={etat.debut} onClick={() => defiler(-1)}>
        <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
          <path d="M12.5 4.5 7 10l5.5 5.5" />
        </svg>
      </button>
      <button type="button" className="rangee-fleche" aria-controls={cible} aria-label={suivant} disabled={etat.fin} onClick={() => defiler(1)}>
        <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
          <path d="M7.5 4.5 13 10l-5.5 5.5" />
        </svg>
      </button>
    </div>
  )
}
