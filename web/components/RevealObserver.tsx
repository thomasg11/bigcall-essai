'use client'

import { useEffect } from 'react'

// Les graphiques s'animent quand ils entrent à l'écran ; le reste de la page ne bouge pas.
// Chaque graphique est TOUJOURS dans son état final par défaut : sans JavaScript, avec « moins de
// mouvement », ou si l'observateur ne se déclenche jamais (onglet en arrière-plan, capture sans
// fenêtre), on voit les vraies valeurs, jamais une jauge à zéro ou des barres absentes. Ici, on ajoute
// seulement .anime à l'apparition : la CSS rejoue alors le graphique depuis zéro (keyframes).
export function RevealObserver() {
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    if (!('IntersectionObserver' in window)) return
    const graphiques = Array.from(document.querySelectorAll<HTMLElement>('[data-graphique]'))
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return
          entry.target.classList.add('anime')
          observer.unobserve(entry.target)
        })
      },
      { rootMargin: '0px 0px -10% 0px', threshold: 0.3 },
    )
    graphiques.forEach((g) => observer.observe(g))
    return () => observer.disconnect()
  }, [])
  return null
}
