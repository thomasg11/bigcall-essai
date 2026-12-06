'use client'

import Link from 'next/link'
import { type RefObject, useEffect, useRef } from 'react'
import { DELAI_FERMETURE, DELAI_OUVERTURE, type EtatMenu, type EvenementMenu, estOuvert, suivant } from '@/lib/menus/survol.mjs'

export interface EntreeMenu {
  href: string
  titre: string
  desc: string
  actif: boolean
}

interface MenuDeroulantProps {
  libelle: string
  entrees: readonly EntreeMenu[]
}

const OUVERTURE = 'menu-ouvert'
const sourisFine = (): boolean => window.matchMedia('(hover: hover) and (pointer: fine)').matches

// Un menu déroulant : <details> natif, donc utilisable sans JavaScript (clic, Entrée, Espace, doigt) ; le
// navigateur annonce lui-même l'état ouvert ou fermé. Avec JavaScript, la machine à états de
// lib/menus/survol.mjs décide : à la souris, le survol ouvre après un court délai et la sortie referme ;
// un clic épingle ; Échap, un clic ailleurs ou l'ouverture d'un autre menu ferment. Au doigt et au
// clavier, seul le clic compte. Le survol ne déplace jamais le focus.
function useMenu(ref: RefObject<HTMLDetailsElement | null>): void {
  useEffect(() => {
    const menu = ref.current
    const bouton = menu?.querySelector('summary')
    if (!menu || !bouton) return
    let etat: EtatMenu = menu.open ? 'epingle' : 'ferme'
    let minuterie: number | undefined
    const attendre = (): void => window.clearTimeout(minuterie)
    const appliquer = (ev: EvenementMenu): void => {
      const avant = estOuvert(etat)
      etat = suivant(etat, ev)
      menu.open = estOuvert(etat)
      if (!avant && menu.open) document.dispatchEvent(new CustomEvent(OUVERTURE, { detail: menu }))
    }
    const clic = (e: MouseEvent): void => {
      e.preventDefault()
      attendre()
      appliquer('clic')
    }
    const entree = (e: PointerEvent): void => {
      if (e.pointerType !== 'mouse' || !sourisFine()) return
      attendre()
      minuterie = window.setTimeout(() => appliquer('survolEntree'), DELAI_OUVERTURE)
    }
    const sortie = (e: PointerEvent): void => {
      if (e.pointerType !== 'mouse') return
      attendre()
      minuterie = window.setTimeout(() => appliquer('survolSortie'), DELAI_FERMETURE)
    }
    const touche = (e: KeyboardEvent): void => {
      if (e.key !== 'Escape' || !menu.open) return
      const focusDedans = menu.contains(document.activeElement)
      appliquer('echap')
      if (focusDedans) bouton.focus()
    }
    // Suivre un lien du panneau ferme le menu : l'en-tête reste en place d'une page à l'autre.
    const lien = (e: MouseEvent): void => {
      if (e.target instanceof Element && e.target.closest('.menu-liste a')) {
        attendre()
        appliquer('clicAilleurs')
      }
    }
    const ailleurs = (e: PointerEvent): void => {
      if (menu.open && e.target instanceof Node && !menu.contains(e.target)) appliquer('clicAilleurs')
    }
    const autre = (e: Event): void => {
      if (menu.open && (e as CustomEvent).detail !== menu) {
        attendre()
        appliquer('autreOuvert')
      }
    }
    // Si le navigateur bascule le <details> de lui-même (recherche dans la page), l'état suit.
    const bascule = (): void => {
      if (menu.open !== estOuvert(etat)) etat = menu.open ? 'epingle' : 'ferme'
    }
    bouton.addEventListener('click', clic)
    menu.addEventListener('pointerenter', entree)
    menu.addEventListener('pointerleave', sortie)
    menu.addEventListener('toggle', bascule)
    menu.addEventListener('click', lien)
    document.addEventListener('keydown', touche)
    document.addEventListener('pointerdown', ailleurs)
    document.addEventListener(OUVERTURE, autre)
    return () => {
      attendre()
      bouton.removeEventListener('click', clic)
      menu.removeEventListener('pointerenter', entree)
      menu.removeEventListener('pointerleave', sortie)
      menu.removeEventListener('toggle', bascule)
      menu.removeEventListener('click', lien)
      document.removeEventListener('keydown', touche)
      document.removeEventListener('pointerdown', ailleurs)
      document.removeEventListener(OUVERTURE, autre)
    }
  }, [ref])
}

export function MenuDeroulant({ libelle, entrees }: MenuDeroulantProps) {
  const ref = useRef<HTMLDetailsElement>(null)
  useMenu(ref)
  const dedans = entrees.some((e) => e.actif)
  return (
    <details ref={ref} className={dedans ? 'menu menu-dedans' : 'menu'}>
      <summary className="menu-bouton">
        {libelle}
        <svg className="menu-chevron" viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
          <path d="M2.5 4.5 6 8l3.5-3.5" />
        </svg>
      </summary>
      <ul className="menu-liste" role="list">
        {entrees.map((e) => (
          <li key={e.href}>
            <Link href={e.href} className="menu-entree" aria-current={e.actif ? 'page' : undefined}>
              <span className="menu-titre">{e.titre}</span>
              <span className="menu-desc">{e.desc}</span>
            </Link>
          </li>
        ))}
      </ul>
    </details>
  )
}
