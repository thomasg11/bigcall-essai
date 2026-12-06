'use client'

import { useEffect } from 'react'

// Les panneaux s'ouvrent par leur ancre (:target), sans JavaScript.
// Ici, on ajoute : le focus dans le panneau, le reste de la page inerte, Échap pour fermer.

function idDuHash(): string {
  return decodeURIComponent(window.location.hash.slice(1))
}

function openPanel(): HTMLElement | null {
  const id = idDuHash()
  if (!id) return null
  const node = document.getElementById(id)
  return node?.hasAttribute('data-panneau') ? node : null
}

function setPageInert(inert: boolean): void {
  document.querySelectorAll<HTMLElement>('[data-inertable]').forEach((el) => {
    el.inert = inert
  })
}

function sync(): void {
  const panel = openPanel()
  setPageInert(panel !== null)
  if (panel) {
    panel.querySelector<HTMLElement>('[role="dialog"]')?.focus({ preventScroll: true })
    return
  }
  const opener = document.getElementById(idDuHash())
  if (opener?.id.startsWith('ouvrir-')) opener.focus({ preventScroll: true })
}

function onKeyDown(event: KeyboardEvent): void {
  if (event.key !== 'Escape') return
  const retour = openPanel()?.dataset.retour
  if (!retour) return
  event.preventDefault()
  window.location.hash = retour
}

export function PanelKeys() {
  useEffect(() => {
    sync()
    window.addEventListener('hashchange', sync)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('hashchange', sync)
      document.removeEventListener('keydown', onKeyDown)
      setPageInert(false)
    }
  }, [])
  return null
}
