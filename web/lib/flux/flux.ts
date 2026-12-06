import { construireAtom, idStable, type EntreeAtom } from '@/lib/flux/atom.mjs'
import { type Locale, fill, getMessages, texteDonnee } from '@/lib/i18n'
import { titreNouvelle } from '@/components/tableau/Nouvelle'
import { type Tableau, lireTableau } from '@/lib/projets/tableau'
import { fluxPath, projetPath, sectionPath } from '@/lib/routes'
import { BASE_PATH, SITE_URL } from '@/lib/site'

// L'origine publique du site (SITE_URL), si elle est connue. Sans elle, les liens des flux sont relatifs :
// un lecteur de flux les résout par rapport à l'adresse du flux. Aucun domaine n'est inventé.
export function originePublique(): string {
  if (!SITE_URL) return ''
  try {
    return new URL(SITE_URL).origin
  } catch {
    throw new Error(`Flux : SITE_URL « ${SITE_URL} » n'est pas une adresse valide`)
  }
}

const adresse = (chemin: string): string => `${originePublique()}${BASE_PATH}${chemin}`

// Le flux Atom d'une langue : tout le site, ou un seul projet. Les entrées sont les nouvelles du fil.
export function fluxAtom(locale: Locale, slug?: string, tableau: Tableau = lireTableau()): string {
  const m = getMessages(locale)
  const f = m.suivre
  const vue = slug ? tableau.projets.find((v) => v.projet.slug === slug) : undefined
  if (slug && !vue) throw new Error(`Flux : projet inconnu « ${slug} »`)
  const nouvelles = vue ? tableau.fil.filter((n) => n.projet === slug) : tableau.fil
  const entrees: EntreeAtom[] = nouvelles.map((n) => ({
    // Clé stable : projet, date, ordre, type et titre français (identique d'une construction à l'autre).
    id: idStable(`entree|${locale}|${n.projet ?? 'site'}|${n.date}|${n.ordre}|${n.type}|${n.qui ?? ''}|${titreNouvelle(n, tableau.projets, 'fr')}`),
    titre: titreNouvelle(n, tableau.projets, locale),
    resume: n.detail ? texteDonnee(n.detail[locale], locale) : null,
    lien: adresse(n.projet ? projetPath(locale, n.projet) : sectionPath(locale, 'nouvelles')),
    jour: n.date,
    auteur: n.qui ? `@${n.qui}` : null,
  }))
  const titre = vue ? fill(f.fluxProjetTitre, { projet: vue.projet.titre[locale] }) : fill(f.fluxSiteTitre)
  return construireAtom({
    id: idStable(`flux|${locale}|${slug ?? 'site'}`),
    langue: locale,
    titre,
    sousTitre: fill(f.fluxSousTitre),
    lien: adresse(vue ? projetPath(locale, vue.projet.slug) : sectionPath(locale, 'nouvelles')),
    lienSelf: adresse(fluxPath(locale, slug)),
    auteur: fill('{name}'),
    jourParDefaut: tableau.releve,
    entrees,
  })
}

export const reponseAtom = (xml: string): Response =>
  new Response(xml, { headers: { 'content-type': 'application/atom+xml; charset=utf-8' } })
