import type { Metadata } from 'next'
import { notFound } from 'next/navigation'
import '../../../resultats.css'
import { PagePersonne } from '@/components/pages/PagePersonne'
import { PageProjet } from '@/components/pages/PageProjet'
import { LOCALES, type Locale, fill, getMessages, isLocale } from '@/lib/i18n'
import { pageMetadata, titrePage } from '@/lib/meta'
import { lireTableau, projetVue, type ProjetVue } from '@/lib/projets/tableau'
import { compteValide } from '@/lib/projets/valider.mjs'
import { SECTIONS, personnePath, projetPath, sectionDe } from '@/lib/routes'

// Les sous-pages : un projet (/fr/projets/<slug>/, /en/projects/<slug>/) et une personne
// (/fr/personnes/<compte>/, /en/people/<compte>/). Les autres sections n'en ont pas.
export const dynamicParams = false

type Params = { lang: string; section: string; slug: string }

// Génération « de bas en haut » (doc Next 16, generateStaticParams) : [section] n'a pas de layout, donc
// cette page génère elle-même `section` avec `slug`. Jamais de tableau vide : une erreur claire s'il n'y a
// aucun projet ou aucune personne. Le @compte sert d'adresse : sa forme est revérifiée ici.
export function generateStaticParams({ params }: { params: { lang?: string } }): Params[] {
  const langues = params.lang && isLocale(params.lang) ? [params.lang] : LOCALES
  const tableau = lireTableau()
  const slugs = tableau.projets.map((v) => v.projet.slug)
  const comptes = tableau.personnes.map((p) => p.compte)
  if (slugs.length === 0) throw new Error('Tableau de bord : aucun projet dans projets/, la route des projets serait vide.')
  if (comptes.length === 0) throw new Error('Tableau de bord : aucune personne dans projets/, la route des personnes serait vide.')
  const fautif = comptes.find((c) => !compteValide(c))
  if (fautif !== undefined) throw new Error(`Tableau de bord : « ${fautif} » n'est pas un @compte GitHub valable pour une adresse.`)
  return langues.flatMap((lang) => [
    ...slugs.map((slug) => ({ lang, section: SECTIONS.projets[lang], slug })),
    ...comptes.map((slug) => ({ lang, section: SECTIONS.personnes[lang], slug })),
  ])
}

interface PageProps {
  params: Promise<Params>
}

type Lecture = { locale: Locale; vue: ProjetVue; compte: null } | { locale: Locale; vue: null; compte: string }

async function lire(params: PageProps['params']): Promise<Lecture> {
  const { lang, section, slug } = await params
  if (!isLocale(lang)) notFound()
  const quoi = sectionDe(lang, section)
  if (quoi === 'projets') {
    const vue = projetVue(lireTableau(), slug)
    if (!vue) notFound()
    return { locale: lang, vue, compte: null }
  }
  if (quoi === 'personnes' && compteValide(slug) && lireTableau().personnes.some((p) => p.compte === slug)) {
    return { locale: lang, vue: null, compte: slug }
  }
  notFound()
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const lecture = await lire(params)
  const { locale } = lecture
  if (lecture.vue) {
    const { projet } = lecture.vue
    return pageMetadata(locale, (l) => projetPath(l, projet.slug), titrePage(projet.titre[locale]), projet.probleme[locale])
  }
  const compte = lecture.compte
  const t = getMessages(locale).personnePage
  return pageMetadata(locale, (l) => personnePath(l, compte), titrePage(`@${compte}`), fill(t.metaDescription, { compte }))
}

export default async function SousPage({ params }: PageProps) {
  const lecture = await lire(params)
  if (lecture.vue) return <PageProjet vue={lecture.vue} tableau={lireTableau()} locale={lecture.locale} />
  return <PagePersonne compte={lecture.compte} tableau={lireTableau()} locale={lecture.locale} />
}
