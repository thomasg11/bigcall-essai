export interface Soutien {
  rang: number
  date: string
  anonyme: boolean
  nom: string | null
  compte: string | null
  logo: string | null
  message: string | null
  montant: number | null
  devise: string | null
  montantPublic: boolean
}

export type VueSoutiens = 'derniers' | 'grands'

export const NOM_MAX: number
export const MESSAGE_MAX: number
export function validerSoutiens(brut: unknown, fichier?: string): Soutien[]
export function comptesSoutiens(soutiens: readonly Soutien[]): Set<string>
export function trierSoutiens(soutiens: readonly Soutien[], vue: VueSoutiens): Soutien[]
