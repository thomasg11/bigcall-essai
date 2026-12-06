import type { Metadata } from 'next'
import { Hero } from '@/components/Hero'
import { Projets } from '@/components/Defis'
import { Rejoindre } from '@/components/Rejoindre'
import { Recents } from '@/components/tableau/Recents'
import { Defilant } from '@/components/soutiens/Defilant'
import { type Locale, isLocale } from '@/lib/i18n'
import { homeMetadata } from '@/lib/meta'
import { lireTableau } from '@/lib/projets/tableau'
import { sectionPath } from '@/lib/routes'

interface PageProps {
  params: Promise<{ lang: string }>
}

async function localeOf(params: PageProps['params']): Promise<Locale> {
  const { lang } = await params
  return isLocale(lang) ? lang : 'fr'
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  return homeMetadata(await localeOf(params))
}

// L'accueil : le tableau de bord. Accroche et compteurs, projets, nouvelles et personnes.
export default async function HomePage({ params }: PageProps) {
  const locale = await localeOf(params)
  const tableau = lireTableau()
  return (
    <>
      <main id="contenu" tabIndex={-1} data-inertable="">
        <Hero locale={locale} compteurs={tableau.compteurs} derniere={tableau.fil[0]} projets={tableau.projets} />
        <Projets locale={locale} tableau={tableau} />
        <Recents locale={locale} tableau={tableau} />
        {/* Le bandeau des soutiens n'apparaît sur l'accueil qu'à partir d'un soutien. */}
        {tableau.soutiens.length > 0 ? (
          <Defilant soutiens={tableau.soutiens} locale={locale} versSoutenir={`${sectionPath(locale, 'soutiens')}#soutenir`} id="bandeau-soutiens-accueil" />
        ) : null}
      </main>
      {tableau.projets.map((vue) => (
        <Rejoindre key={vue.projet.slug} vue={vue} locale={locale} />
      ))}
    </>
  )
}
