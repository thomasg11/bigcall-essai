'use client'

import { useEffect } from 'react'

// Une ancre qui vise un élément dans un <details> fermé l'ouvre, puis on y défile. Sans JavaScript, le
// contenu reste accessible en ouvrant le repli à la main.
export function OuvrirAncre() {
  useEffect(() => {
    const ouvrir = (): void => {
      const id = decodeURIComponent(window.location.hash.slice(1))
      const cible = id ? document.getElementById(id) : null
      const repli = cible?.closest('details')
      if (cible && repli && !repli.open) {
        repli.open = true
        cible.scrollIntoView()
      }
    }
    ouvrir()
    window.addEventListener('hashchange', ouvrir)
    return () => window.removeEventListener('hashchange', ouvrir)
  }, [])
  return null
}
