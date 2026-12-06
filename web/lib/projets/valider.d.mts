// Types de valider.mjs : la forme vérifiée des fichiers du dossier projets/.

export type Langue = 'fr' | 'en'
export type Bilingue = Record<Langue, string>
export type Etape = 'probleme' | 'simulateur' | 'charte_redigee' | 'charte_signee' | 'ouvert' | 'premiere_regle' | 'vote'
export type TypeNouvelle = 'decision' | 'cap' | 'etape'

export interface Participant {
  compte: string
  role: Bilingue
  arrivee: string
}

export interface Projet {
  slug: string
  ordre: number
  type: 'mesurable'
  titre: Bilingue
  probleme: Bilingue
  resume: Bilingue
  defi: string | null
  enSuspens: ({ etape: Etape } & Bilingue) | null
  participants: Participant[]
}

export interface Nouvelle {
  date: string
  ordre: number
  type: TypeNouvelle
  qui: string | null
  titre: Bilingue
  detail: Bilingue | null
}

export class ProjetInvalide extends Error {
  constructor(chemin: string, attendu: string)
}

export const LANGUES: readonly Langue[]
export const TYPES_PROJET: readonly string[]
export const ETAPES: readonly Etape[]
export const TYPES_NOUVELLE: readonly TypeNouvelle[]

export function validerProjet(brut: unknown, dossier: string): Projet
export function validerParticipants(brut: unknown, fichier: string): Participant[]
export function validerJournal(brut: unknown, fichier: string): Nouvelle[]
export function verifierAuteurs(journaux: { fichier: string; nouvelles: Nouvelle[] }[], projets: Projet[]): void

export function compteValide(v: unknown): v is string
