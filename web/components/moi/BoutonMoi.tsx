'use client'

import { useSyncExternalStore } from 'react'
import { CLE_MOI, regleMoi } from '@/lib/moi.mjs'

interface BoutonMoiProps {
  compte: string
  cestMoi: string
  plusMoi: string
  note: string
}

interface FenetreMoi {
  bigCallMoi?: { appliquer: () => void }
}

const CHANGEMENT = 'bigcall:moi'

function lire(): string | null {
  try {
    const v = window.localStorage.getItem(CLE_MOI)
    return regleMoi(v) ? v : null
  } catch {
    return null
  }
}

function abonner(rappel: () => void): () => void {
  window.addEventListener('storage', rappel)
  window.addEventListener(CHANGEMENT, rappel)
  return () => {
    window.removeEventListener('storage', rappel)
    window.removeEventListener(CHANGEMENT, rappel)
  }
}

// « C'est mon compte » sur la page d'une personne. Mémorise le @compte dans ce navigateur seulement
// (localStorage), puis demande à public/moi.js de réappliquer sa règle CSS. Aucune donnée n'est envoyée,
// aucun droit n'est donné. Caché sans JavaScript (.besoin-js : montré quand public/moi.js a posé data-js).
export function BoutonMoi({ compte, cestMoi, plusMoi, note }: BoutonMoiProps) {
  const memorise = useSyncExternalStore(abonner, lire, () => null)
  const moi = memorise === compte

  const basculer = (): void => {
    try {
      if (moi) window.localStorage.removeItem(CLE_MOI)
      else if (regleMoi(compte)) window.localStorage.setItem(CLE_MOI, compte)
    } catch {
      return
    }
    ;(window as unknown as FenetreMoi).bigCallMoi?.appliquer()
    window.dispatchEvent(new Event(CHANGEMENT))
  }

  return (
    <div className="besoin-js moi-bloc">
      <button type="button" className="bouton bouton-ligne" onClick={basculer}>
        {moi ? plusMoi : cestMoi}
      </button>
      <p className="note">{note}</p>
    </div>
  )
}
