'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { MenuDeroulant } from './menus/MenuDeroulant'

export interface EntreeNav {
  href: string
  titre: string
  desc: string
}

export interface NavigationProps {
  label: string
  projets: { href: string; titre: string; page: string }
  personnes: { libelle: string; entrees: EntreeNav[] }
  nouvelles: { href: string; titre: string }
  apropos: { libelle: string; entrees: EntreeNav[] }
}

// Projets · Personnes ▾ · Nouvelles · À propos ▾. Les textes et les chiffres sont préparés côté serveur
// (SiteHeader) ; ici, on marque seulement la page courante (aria-current).
export function Navigation({ label, projets, personnes, nouvelles, apropos }: NavigationProps) {
  const pathname = usePathname() ?? ''
  // Avec ou sans « / » final (trailingSlash), la comparaison donne le même résultat.
  const ici = `${pathname.replace(/\/+$/, '')}/`
  const dans = (chemin: string): boolean => ici.startsWith(`${chemin.replace(/[#?].*$/, '').replace(/\/+$/, '')}/`)
  const marquer = (entrees: EntreeNav[]) => entrees.map((e) => ({ ...e, actif: dans(e.href) }))
  return (
    <nav aria-label={label} className="nav">
      <ul>
        <li>
          {/* Les projets sont sur l'accueil : <a> simple vers l'ancre, valable depuis toute page, sans JavaScript. */}
          <a className="nav-lien" href={projets.href} aria-current={dans(projets.page) ? 'page' : undefined}>
            {projets.titre}
          </a>
        </li>
        <li>
          <MenuDeroulant libelle={personnes.libelle} entrees={marquer(personnes.entrees)} />
        </li>
        <li>
          <Link className="nav-lien" href={nouvelles.href} aria-current={dans(nouvelles.href) ? 'page' : undefined}>
            {nouvelles.titre}
          </Link>
        </li>
        <li>
          <MenuDeroulant libelle={apropos.libelle} entrees={marquer(apropos.entrees)} />
        </li>
      </ul>
    </nav>
  )
}
