import type { Metadata } from 'next'
import { LOCALES, type Locale, fill, getMessages } from './i18n'
import { fluxPath, homePath } from './routes'
import { imagePartage } from './marque-meta'
import { BASE_PATH, SITE_NAME } from './site'

export type PathFor = (locale: Locale) => string

// Titre, description et liens hreflang d'une page, pour une langue.
export function pageMetadata(locale: Locale, pathFor: PathFor, title: string, description: string): Metadata {
  const languages: Record<string, string> = Object.fromEntries(
    LOCALES.map((l) => [l, `${BASE_PATH}${pathFor(l)}`]),
  )
  const { images, twitter } = imagePartage(getMessages(locale).accueil.accroche.join(' '))
  return {
    title: fill(title),
    description: fill(description),
    alternates: {
      canonical: `${BASE_PATH}${pathFor(locale)}`,
      languages: { ...languages, 'x-default': `${BASE_PATH}/` },
      // Le flux Atom de la langue, découvrable par les lecteurs de flux (<link rel="alternate">).
      types: { 'application/atom+xml': [{ url: `${BASE_PATH}${fluxPath(locale)}`, title: fill(getMessages(locale).suivre.alternatif) }] },
    },
    // Chaque page redéfinit openGraph, ce qui remplace celui des parents (fusion superficielle, doc Next 16) :
    // l'image de partage est donc reprise ici, sur chaque page.
    openGraph: { locale: locale === 'fr' ? 'fr_FR' : 'en_GB', title: fill(title), description: fill(description), ...(images ? { images } : {}) },
    twitter,
  }
}

// Titre d'une page intérieure : « Page · Big Call ».
export function titrePage(titre: string): string {
  return `${titre} · ${SITE_NAME}`
}

export function homeMetadata(locale: Locale): Metadata {
  const m = getMessages(locale)
  return pageMetadata(locale, homePath, m.meta.title, m.meta.description)
}
