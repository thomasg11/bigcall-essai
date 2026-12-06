// Types de construction.mjs.

export const VARIABLE_CHEMIN_DE_BASE: 'BASE_PATH'
export const VARIABLE_DEPOT: 'BIGCALL_DEPOT'

export class ConfigInvalide extends Error {
  constructor(variable: string, attendu: string)
}

export interface Depot {
  compte: string
  nom: string
  // « compte/dépôt »
  chemin: string
  // « https://github.com/compte/dépôt »
  url: string
}

export function lireCheminDeBase(valeur: string | undefined): string
export function lireDepot(valeur: string | undefined): Depot | null

export function lienRejoindre(depot: Depot, slug: string): string
export function lienSoumettre(depot: Depot): string
export function lienProfil(compte: string): string
