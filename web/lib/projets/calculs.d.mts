// Types de calculs.mjs.
import type { Bilingue, Etape, Projet, TypeNouvelle } from './valider.mjs'

export interface EtatEtapes {
  franchies: boolean[]
  courante: number
}

export function etapesDuProjet(entree: {
  aSimulateur: boolean
  charte: { signeePar: string | null; ouvert: boolean } | null
  aRegleAdmise: boolean
  enSuspens: { etape: Etape } | null
}): EtatEtapes

export interface PointActivite {
  jour: string
  n: number
}

export function fenetre(fin: string, jours?: number): string[]
export function compterParJour(dates: readonly string[], fin: string, jours?: number): PointActivite[]
export function additionner(series: readonly (PointActivite[] | null)[]): PointActivite[] | null

// Une nouvelle du fil : celles des journaux, rattachées à un projet ou au site (projet null), et les arrivées.
export interface NouvelleFil {
  date: string
  ordre: number
  type: TypeNouvelle | 'arrivee'
  qui: string | null
  projet: string | null
  titre: Bilingue | null
  detail: Bilingue | null
}

export function arrivees(projets: readonly Projet[]): NouvelleFil[]
export function trierFil(nouvelles: readonly NouvelleFil[]): NouvelleFil[]

export interface Compteurs {
  projets: number
  participants: number
  decisions: number
}

export function compteurs(projets: readonly Projet[], fil: readonly NouvelleFil[]): Compteurs

export interface Personne {
  compte: string
  arrivee: string
  projets: { slug: string; role: Bilingue; arrivee: string }[]
  decisions: number
  reglesAdmises: number
  // Essais inscrits au registre (0 sans registre).
  essais: number
}

// Un essai inscrit au registre, tel que personnes() le lit.
export interface EssaiInscrit {
  auteur: string
  quand: string
}

export function avecParticipantsDuRegistre<P extends Pick<Projet, 'slug' | 'participants'>>(
  projets: readonly P[],
  ajouts: readonly { projet: string; participants: readonly Projet['participants'][number][] }[],
): P[]

export function cleCompte(compte: string): string
export function memeCompte(a: unknown, b: unknown): boolean

export function personnes(
  projets: readonly Projet[],
  fil: readonly NouvelleFil[],
  admis?: readonly string[],
  inscrits?: readonly EssaiInscrit[],
): Personne[]
