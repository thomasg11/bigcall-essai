import type { Locale } from './i18n'
import { BASE_PATH } from './site'

// Les adresses du site. Une section a un nom d'adresse par langue ; ce n'est pas un texte affiché.
export const SECTIONS = {
  projets: { fr: 'projets', en: 'projects' },
  // Menu Personnes : contributeurs (adresse d'origine conservée), connecter son agent, soutiens.
  personnes: { fr: 'personnes', en: 'people' },
  agent: { fr: 'ton-agent', en: 'your-agent' },
  soutiens: { fr: 'soutiens', en: 'supporters' },
  nouvelles: { fr: 'nouvelles', en: 'news' },
  // Menu À propos : ce que c'est, comment ça marche (adresse d'origine du « principe »), état, suivre.
  apropos: { fr: 'a-propos', en: 'about' },
  principe: { fr: 'principe', en: 'principle' },
  etat: { fr: 'etat', en: 'status' },
  suivre: { fr: 'suivre', en: 'follow' },
  resultats: { fr: 'resultats', en: 'results' },
} as const satisfies Record<string, Record<Locale, string>>

export type Section = keyof typeof SECTIONS

export const NOMS_SECTIONS = Object.keys(SECTIONS) as Section[]

export function sectionDe(locale: Locale, slug: string): Section | null {
  return NOMS_SECTIONS.find((s) => SECTIONS[s][locale] === slug) ?? null
}

export function homePath(locale: Locale): string {
  return `/${locale}/`
}

export function sectionPath(locale: Locale, section: Section): string {
  return `/${locale}/${SECTIONS[section][locale]}/`
}

export function projetPath(locale: Locale, slug: string): string {
  return `${sectionPath(locale, 'projets')}${slug}/`
}

// La page d'une personne : son @compte GitHub (validé par compteValide) sert de segment d'adresse.
export function personnePath(locale: Locale, compte: string): string {
  return `${sectionPath(locale, 'personnes')}${compte}/`
}

// Lien vers une ancre d'une page, valable depuis n'importe quelle page et sans JavaScript : chemin complet,
// avec le sous-chemin d'hébergement. À mettre dans un <a> simple, pas dans <Link> (qui ajouterait le
// sous-chemin une seconde fois).
export function ancre(chemin: string, id: string): string {
  return `${BASE_PATH}${chemin}#${id}`
}

// Le même endroit dans l'autre langue, pour la bascule FR | EN (chemin sans le sous-chemin d'hébergement).
export function memeEndroit(pathname: string, from: Locale, to: Locale): string {
  const [, , slug, ...reste] = pathname.split('/')
  const section = slug ? sectionDe(from, slug) : null
  if (!section) return homePath(to)
  const suite = reste.filter(Boolean).join('/')
  return suite ? `${sectionPath(to, section)}${suite}/` : sectionPath(to, section)
}

// Les flux Atom, générés à la construction (app/flux/…/atom.xml/route.ts). Le nom de fichier porte
// l'extension : avec trailingSlash, Next ne lui ajoute pas de « / ».
export function fluxPath(locale: Locale, projet?: string): string {
  return projet ? `/flux/${locale}/${projet}/atom.xml` : `/flux/${locale}/atom.xml`
}
