import type { Bilingue, Etape, Projet } from './valider.mjs'
import type { EssaiInscrit, NouvelleFil, PointActivite } from './calculs.mjs'

export interface Tuile {
  genre: 'objectif' | 'garde_fou'
  mesure: string
  portee: 'zone' | 'total'
  sens: string
}
export function tuilesCharte(charte: { objectif: { mesure: string; zone: string; sens: string }; gardeFous: { mesure: string; portee: string }[] }): Tuile[]

export type CleAction = 'agent' | 'suivre' | 'rejoindre'
export interface Action {
  cle: CleAction
  etat: 'disponible' | 'apercu' | 'attente' | 'absent'
  raison?: 'depot' | 'charte' | 'signature' | 'ouverture' | null
}
export function actionsProjet(entree: { charte: { signee: boolean; ouvert: boolean } | null; depot: string | null }): Action[]

export function manquePourSuivante(etapes: { courante: number }, enSuspens: { etape: Etape } | null): Etape | 'suspens' | null

export interface FaitsPersonne {
  compte: string
  arrivee: string
  projets: { slug: string; role: Bilingue }[]
  decisions: NouvelleFil[]
  entrees: NouvelleFil[]
  reglesAdmises: number
  // Essais inscrits au registre (0 sans registre).
  essais: number
  releve: PointActivite[]
}
export function faitsPersonne(
  compte: string,
  donnees: {
    projets: readonly Projet[]
    fil: readonly NouvelleFil[]
    admis?: readonly string[]
    releve: string
    jours?: number
    inscrits?: readonly EssaiInscrit[]
  },
): FaitsPersonne
