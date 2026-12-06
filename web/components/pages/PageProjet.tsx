import { ConsignePanel } from '@/components/ConsignePanels'
import { OuvrirAncre } from '@/components/OuvrirAncre'
import { Rejoindre } from '@/components/Rejoindre'
import type { Locale } from '@/lib/i18n'
import type { Tableau, ProjetVue } from '@/lib/projets/tableau'
import { Comprendre } from './projet/Comprendre'
import { Concret } from './projet/Concret'
import { Maintenant } from './projet/Maintenant'
import { Reussir } from './projet/Reussir'
import { Suivi } from './projet/Suivi'

interface PageProjetProps {
  vue: ProjetVue
  tableau: Tableau
  locale: Locale
}

// La page d'un projet, en trois temps : comprendre (le problème, son schéma, l'essentiel), avoir envie (ce
// qu'il faut réussir, ce que tu peux faire maintenant), suivre et vérifier (où on en est, qui fait quoi,
// les décisions, puis le détail technique replié).
export function PageProjet({ vue, tableau, locale }: PageProjetProps) {
  const derniere = tableau.fil.find((n) => n.projet === vue.projet.slug && n.type === 'decision')
  return (
    <>
      <main id="contenu" tabIndex={-1} data-inertable="">
        <Comprendre vue={vue} projets={tableau.projets} derniere={derniere} locale={locale} />
        {vue.charte ? <Reussir charte={vue.charte} slug={vue.projet.slug} locale={locale} /> : null}
        <Maintenant vue={vue} locale={locale} />
        <Suivi vue={vue} projets={tableau.projets} fil={tableau.fil} locale={locale} />
        <Concret vue={vue} locale={locale} />
      </main>
      <Rejoindre vue={vue} locale={locale} />
      {vue.charte ? <ConsignePanel locale={locale} charte={vue.charte} /> : null}
      <OuvrirAncre />
    </>
  )
}
