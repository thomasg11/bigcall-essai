import fr from '@/messages/fr.json'
import en from '@/messages/en.json'
import pagesFr from '@/messages/pages.fr.json'
import pagesEn from '@/messages/pages.en.json'
import projetFr from '@/messages/projet.fr.json'
import projetEn from '@/messages/projet.en.json'
import { SITE_NAME } from './site'

export const LOCALES = ['fr', 'en'] as const
export type Locale = (typeof LOCALES)[number]

// Les textes sont répartis en deux fichiers par langue (le tableau de bord, puis les pages des menus
// Personnes et À propos) pour rester lisibles ; ils sont réunis ici, sans clé commune.
export type Messages = typeof fr & typeof pagesFr & typeof projetFr

const MESSAGES: Record<Locale, Messages> = { fr: { ...fr, ...pagesFr, ...projetFr }, en: { ...en, ...pagesEn, ...projetEn } }

export function isLocale(value: string): value is Locale {
  return (LOCALES as readonly string[]).includes(value)
}

export function getMessages(locale: Locale): Messages {
  return MESSAGES[locale]
}

export function otherLocale(locale: Locale): Locale {
  return locale === 'fr' ? 'en' : 'fr'
}

// Remplace {cle} par sa valeur ; {name} vaut toujours le nom du site.
export function fill(template: string, vars: Readonly<Record<string, string>> = {}): string {
  const all: Record<string, string> = { name: SITE_NAME, ...vars }
  return template.replace(/\{(\w+)\}/g, (match, key: string) => all[key] ?? match)
}

// Texte venu des fichiers de projets/ : le nom du site remplacé, et en français les espaces insécables
// avant « : ; ? ! » et à l'intérieur des guillemets, pour qu'on puisse écrire les fichiers simplement.
export function texteDonnee(texte: string, locale: Locale): string {
  const rempli = fill(texte)
  if (locale !== 'fr') return rempli
  return rempli.replace(/ ([:;?!»])/g, ' $1').replace(/« /g, '« ')
}

// Date AAAA-MM-JJ en clair, dans la langue de la page (lue en temps universel : la page est construite une fois).
export function dateCourte(iso: string, locale: Locale): string {
  const jour = new Date(`${iso}T00:00:00Z`)
  if (Number.isNaN(jour.getTime())) return iso
  return new Intl.DateTimeFormat(locale === 'fr' ? 'fr-FR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(jour)
}

// Jour et mois seulement (« 4 déc. »), pour les axes des graphiques.
export function jourCourt(iso: string, locale: Locale): string {
  const jour = new Date(`${iso}T00:00:00Z`)
  if (Number.isNaN(jour.getTime())) return iso
  return new Intl.DateTimeFormat(locale === 'fr' ? 'fr-FR' : 'en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(jour)
}
