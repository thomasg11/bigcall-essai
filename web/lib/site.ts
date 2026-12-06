// Le nom du site n'est écrit qu'ici. Les textes l'appellent par {name}.
export const SITE_NAME = 'Big Call'

// Sous-chemin d'hébergement, repris de next.config.ts (variable BASE_PATH, validée là ; vide par défaut).
export const BASE_PATH: string = process.env.NEXT_PUBLIC_BASE_PATH ?? ''

// Adresse publique facultative, pour des liens hreflang absolus.
export const SITE_URL: string | undefined = process.env.SITE_URL || undefined

// Le dépôt public (DEPOT_PUBLIC) est dans lib/depot.ts : il vient de la variable de construction
// BIGCALL_DEPOT, lue côté serveur seulement. Voir README-construction.md.

// Les comptes du site ailleurs (réseaux, forge). Vide tant qu'ils n'existent pas : un compte absent
// n'affiche rien dans le pied de page, ni icône grisée ni lien mort. Exemple, le jour venu :
// { genre: 'github', url: 'https://github.com/…', libelle: 'GitHub' }
export type GenreSocial = 'github' | 'x' | 'discord' | 'bluesky' | 'mastodon'
export interface LienSocial {
  genre: GenreSocial
  url: string
  libelle: string
}
export const LIENS_SOCIAUX: readonly LienSocial[] = []

// Le lien de soutien, vers le service de paiement choisi par le propriétaire (pas encore choisi). Tant qu'il
// vaut null, la page Soutiens dit que le soutien n'est pas ouvert : aucun bouton, aucun formulaire.
export const LIEN_SOUTIEN: string | null = null

// Montants suggérés, affichés seulement s'ils sont définis ici ET si LIEN_SOUTIEN existe. Aucun aujourd'hui.
export interface PalierSoutien {
  montant: number
  devise: string
}
export const PALIERS_SOUTIEN: readonly PalierSoutien[] = []
