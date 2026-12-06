import type { Metadata } from 'next'
import { notFound } from 'next/navigation'
import '../../resultats.css'
import { PageAgent } from '@/components/pages/PageAgent'
import { PageApropos } from '@/components/pages/PageApropos'
import { PageEtat } from '@/components/pages/PageEtat'
import { PageNouvelles } from '@/components/pages/PageNouvelles'
import { PagePersonnes } from '@/components/pages/PagePersonnes'
import { PagePrincipe } from '@/components/pages/PagePrincipe'
import { PageProjets } from '@/components/pages/PageProjets'
import { PageResultats } from '@/components/pages/PageResultats'
import { PageSoutiens } from '@/components/pages/PageSoutiens'
import { PageSuivre } from '@/components/pages/PageSuivre'
import { LOCALES, type Locale, getMessages, isLocale } from '@/lib/i18n'
import { pageMetadata, titrePage } from '@/lib/meta'
import { NOMS_SECTIONS, SECTIONS, type Section, sectionDe, sectionPath } from '@/lib/routes'

// Les pages de premier niveau, dont le nom d'adresse change avec la langue (projets/projects, …).
export const dynamicParams = false

// Appelée une fois par langue, avec `lang` fourni par le layout [lang]. Jamais de tableau vide : si la langue
// manquait, on génère les deux langues complètes (lang et section), ce que la doc permet depuis une page enfant.
export function generateStaticParams({ params }: { params: { lang?: string } }): { lang: string; section: string }[] {
  const langues = params.lang && isLocale(params.lang) ? [params.lang] : LOCALES
  return langues.flatMap((lang) => NOMS_SECTIONS.map((s) => ({ lang, section: SECTIONS[s][lang] })))
}

interface PageProps {
  params: Promise<{ lang: string; section: string }>
}

async function lire(params: PageProps['params']): Promise<{ locale: Locale; section: Section }> {
  const { lang, section } = await params
  const trouvee = isLocale(lang) ? sectionDe(lang, section) : null
  if (!isLocale(lang) || !trouvee) notFound()
  return { locale: lang, section: trouvee }
}

function textesMeta(locale: Locale, section: Section): { titre: string; description: string } {
  const m = getMessages(locale)
  switch (section) {
    case 'projets':
      return { titre: titrePage(m.projets.titre), description: m.projets.metaDescription }
    case 'personnes':
      return { titre: titrePage(m.personnes.titre), description: m.personnes.metaDescription }
    case 'nouvelles':
      return { titre: titrePage(m.nouvelles.titre), description: m.nouvelles.metaDescription }
    case 'principe':
      return { titre: titrePage(m.principe.fonctionnementTitre), description: m.principePage.metaDescription }
    case 'agent':
      return { titre: titrePage(m.agentPage.titre), description: m.agentPage.metaDescription }
    case 'soutiens':
      return { titre: titrePage(m.soutiensPage.titre), description: m.soutiensPage.metaDescription }
    case 'apropos':
      return { titre: titrePage(m.aproposPage.titre), description: m.aproposPage.metaDescription }
    case 'etat':
      return { titre: titrePage(m.etatPage.titre), description: m.etatPage.metaDescription }
    case 'suivre':
      return { titre: titrePage(m.suivre.titre), description: m.suivre.metaDescription }
    case 'resultats':
      return { titre: m.results.metaTitle, description: m.results.metaDescription }
  }
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { locale, section } = await lire(params)
  const { titre, description } = textesMeta(locale, section)
  return pageMetadata(locale, (l) => sectionPath(l, section), titre, description)
}

export default async function SectionPage({ params }: PageProps) {
  const { locale, section } = await lire(params)
  switch (section) {
    case 'projets':
      return <PageProjets locale={locale} />
    case 'personnes':
      return <PagePersonnes locale={locale} />
    case 'nouvelles':
      return <PageNouvelles locale={locale} />
    case 'principe':
      return <PagePrincipe locale={locale} />
    case 'agent':
      return <PageAgent locale={locale} />
    case 'soutiens':
      return <PageSoutiens locale={locale} />
    case 'apropos':
      return <PageApropos locale={locale} />
    case 'etat':
      return <PageEtat locale={locale} />
    case 'suivre':
      return <PageSuivre locale={locale} />
    case 'resultats':
      return <PageResultats locale={locale} />
  }
}
