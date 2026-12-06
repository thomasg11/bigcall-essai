import { type Locale, fill, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'
import { ancre, fluxPath, homePath, projetPath, sectionPath } from '@/lib/routes'
import { DEPOT_PUBLIC } from '@/lib/depot'
import type { EntreeNav, NavigationProps } from '../Navigation'

type Formes = { zero: string; un: string; plusieurs: string }
export const pluriel = (f: Formes, n: number): string => fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

export interface GroupeNav {
  cle: 'projets' | 'nouvelles' | 'personnes' | 'apropos'
  titre: string
  entrees: EntreeNav[]
}

// La seule source des liens du site : les menus de l'en-tête et le plan du pied de page la lisent tous
// les deux, ils ne peuvent pas diverger. Chaque entrée mène à une page (ou un flux) qui existe ; chaque
// description qui porte un nombre le calcule ; la ligne à copier n'est promise que si le dépôt public existe.
// Les adresses sont sans le sous-chemin d'hébergement : elles vont dans <Link>, qui l'ajoute lui-même.
export function structureNav(locale: Locale): GroupeNav[] {
  const m = getMessages(locale)
  const n = m.menu
  const tableau = lireTableau()
  const entree = (section: Parameters<typeof sectionPath>[1], titre: string, desc: string): EntreeNav => ({
    href: sectionPath(locale, section),
    titre,
    desc,
  })
  return [
    {
      cle: 'projets',
      titre: m.nav.projets,
      entrees: [
        { href: `${homePath(locale)}#projets`, titre: m.pied.tousProjets, desc: '' },
        ...tableau.projets.map((v) => ({ href: projetPath(locale, v.projet.slug), titre: v.projet.titre[locale], desc: '' })),
      ],
    },
    {
      cle: 'nouvelles',
      titre: m.nav.nouvelles,
      entrees: [
        { href: sectionPath(locale, 'nouvelles'), titre: m.pied.toutesNouvelles, desc: '' },
        { href: fluxPath(locale), titre: m.pied.flux, desc: '' },
      ],
    },
    {
      cle: 'personnes',
      titre: n.personnes,
      entrees: [
        entree('personnes', n.contributeurs.titre, pluriel(n.contributeurs.desc, tableau.personnes.length)),
        entree('agent', n.agent.titre, DEPOT_PUBLIC ? n.agent.desc : n.agent.descAttente),
        entree('soutiens', n.soutiens.titre, pluriel(n.soutiens.desc, tableau.soutiens.length)),
      ],
    },
    {
      cle: 'apropos',
      titre: n.apropos,
      entrees: [
        entree('apropos', n.apropos_.titre, n.apropos_.desc),
        entree('principe', n.fonctionnement.titre, n.fonctionnement.desc),
        entree('etat', n.etat.titre, n.etat.desc),
        entree('suivre', n.suivre.titre, n.suivre.desc),
      ],
    },
  ]
}

const groupe = (groupes: GroupeNav[], cle: GroupeNav['cle']): GroupeNav => {
  const g = groupes.find((x) => x.cle === cle)
  if (!g) throw new Error(`Navigation : groupe « ${cle} » absent`)
  return g
}

// L'en-tête : Projets (ancre de l'accueil) · Personnes ▾ · Nouvelles · À propos ▾.
export function menusNav(locale: Locale): NavigationProps {
  const m = getMessages(locale)
  const groupes = structureNav(locale)
  const [nouvelles] = groupe(groupes, 'nouvelles').entrees
  const menu = (cle: GroupeNav['cle']) => ({ libelle: groupe(groupes, cle).titre, entrees: groupe(groupes, cle).entrees })
  return {
    label: m.nav.label,
    // Un <a> simple (voir Navigation) : l'ancre porte donc le sous-chemin d'hébergement.
    projets: { href: ancre(homePath(locale), 'projets'), titre: m.nav.projets, page: sectionPath(locale, 'projets') },
    personnes: menu('personnes'),
    nouvelles: { href: nouvelles.href, titre: m.nav.nouvelles },
    apropos: menu('apropos'),
  }
}
