// Types de registre.mjs.

export type Statut = 'promue' | 'rejetée' | 'forme' | 'doublon' | 'quota' | 'écartée'

// La part d'une entrée du registre que le site montre.
export interface EntreeRegistre {
  quand: string
  auteur: string
  empreinte: string
  statut: Statut
  versionCharte: string
}

export interface JournalDefi {
  nom: string
  entrees: EntreeRegistre[]
}

export interface Registre {
  defis: JournalDefi[]
}

// Un essai, avec son défi.
export interface Inscrit {
  defi: string
  auteur: string
  quand: string
  statut: Statut
}

export const STATUTS: readonly Statut[]
export const STATUTS_JUGES: readonly Statut[]
export const STATUTS_QUOTA: readonly Statut[]
export const LIMITES: { readonly octetsParFichier: number; readonly caracteresParLigne: number }

export class RegistreInvalide extends Error {
  constructor(ou: string, raison: string)
}

export function jourUtc(quand: string): string
export function validerEntree(brut: unknown, ou: string): EntreeRegistre
export function lireJournal(texte: string, defi: string, fichier: string): JournalDefi
export function inscrits(registre: Registre | null): Inscrit[]

export interface DefiAComparer {
  nom: string
  compteurs?: Record<string, number>
  verdicts?: { statut: string; empreinte: string; auteur: string }[]
  credits?: Record<string, number>
}
export function ecartsAvecResultats(registre: Registre, defisDonnees: readonly DefiAComparer[] | null): string[]
