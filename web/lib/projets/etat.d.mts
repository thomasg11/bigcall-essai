export type StatutEtat = 'fait' | 'en_cours' | 'pas_encore'

export type PieceEtat =
  | { cle: 'moteur' | 'soumission' | 'decisions' | 'vote' | 'enquete'; statut: StatutEtat }
  | {
      cle: 'defi'
      projet: string
      statut: StatutEtat
      version?: string
      manque: 'charte' | 'suspens' | 'signature' | 'ouverture' | null
    }

export interface EntreeEtat {
  moteur: boolean
  depot: string | null
  projets: { slug: string; charte: { version: string; signee: boolean; ouvert: boolean } | null; enSuspens: boolean }[]
}

export const STATUTS_ETAT: readonly StatutEtat[]
export function etatDuProjet(entree: EntreeEtat): PieceEtat[]
export function decompte(pieces: readonly PieceEtat[]): Record<StatutEtat, number>
