import { type Depot, VARIABLE_DEPOT, lireDepot } from './construction.mjs'

// Le dépôt public, lu à la construction dans la variable BIGCALL_DEPOT (https://github.com/<compte>/<dépôt>,
// validée par lib/construction.mjs). Absente ou vide : null, et le site n'affiche aucune adresse de dépôt
// ni aucune ligne à copier ; il dit que ce sera pour l'ouverture.
//
// Lu côté serveur seulement (pages produites à la construction) : ce module n'est importé par aucun
// composant client, pour que les fichiers JavaScript envoyés au navigateur ne changent pas.
export const DEPOT: Depot | null = lireDepot(process.env[VARIABLE_DEPOT])

// Le dépôt sous la forme « compte/dépôt » (repris tel quel dans les textes : https://github.com/{depot}).
export const DEPOT_PUBLIC: string | null = DEPOT ? DEPOT.chemin : null
