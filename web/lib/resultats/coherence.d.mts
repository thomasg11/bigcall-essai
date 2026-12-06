import type { DefiAComparer, Registre } from '../registre/registre.mjs'

export interface CharteComparee {
  version: string
  signeePar: string | null
  ouvert: boolean
  objectif: { mesure: string; zone: string; sens: string; agregat: string } | null
}

export const COMMANDE_REGENERER: string
export function verifierAvecRegistre(
  lecture: { etat: 'absent'; fichier: string } | { etat: 'present'; fichier: string; donnees: { defis: readonly DefiAComparer[] } },
  registre: Registre | null,
): void
export function ecartsCharte(donnees: CharteComparee, fichier: CharteComparee): string[]
export function messageEcart(defi: string, fichierDonnees: string, ecarts: readonly string[]): string
