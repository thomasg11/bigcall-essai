'use client'

import { useEffect, useState, useSyncExternalStore } from 'react'

interface CopyLabels {
  copier: string
  copie: string
  repli: string
}

interface CopyButtonProps {
  targetId: string
  text: string
  labels: CopyLabels
}

type Statut = 'repos' | 'copie' | 'repli'

// Sélectionne le texte affiché, pour qu'on puisse le copier à la main.
function selectText(targetId: string): void {
  const node = document.getElementById(targetId)
  const selection = window.getSelection()
  if (!node || !selection) return
  const range = document.createRange()
  range.selectNodeContents(node)
  selection.removeAllRanges()
  selection.addRange(range)
}

const subscribeNothing = (): (() => void) => () => {}

export function CopyButton({ targetId, text, labels }: CopyButtonProps) {
  // Faux au rendu serveur, vrai dans le navigateur : sans JavaScript, pas de bouton inerte,
  // le texte reste sélectionnable à la main.
  const ready = useSyncExternalStore(subscribeNothing, () => true, () => false)
  const [statut, setStatut] = useState<Statut>('repos')

  useEffect(() => {
    if (statut !== 'copie') return
    const timer = window.setTimeout(() => setStatut('repos'), 2500)
    return () => window.clearTimeout(timer)
  }, [statut])

  if (!ready) return null

  async function copy(): Promise<void> {
    try {
      if (!navigator.clipboard) throw new Error('clipboard unavailable')
      await navigator.clipboard.writeText(text)
      setStatut('copie')
    } catch {
      selectText(targetId)
      setStatut('repli')
    }
  }

  return (
    <div className="copie">
      <button type="button" className="bouton bouton-plein" onClick={copy} data-statut={statut}>
        {statut === 'copie' ? labels.copie : labels.copier}
      </button>
      <p className="copie-statut" role="status">
        {statut === 'repli' ? labels.repli : statut === 'copie' ? labels.copie : ''}
      </p>
    </div>
  )
}
