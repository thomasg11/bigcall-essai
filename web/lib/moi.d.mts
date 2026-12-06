import type { Bilingue } from './projets/valider.mjs'

export const CLE_MOI: string
export function regleMoi(compte: unknown): string | null
export function estPorteur(role: Bilingue): boolean
export function projetsDuCompte(
  compte: unknown,
  projets: readonly { slug: string; participants: readonly { compte: string; role: Bilingue }[] }[],
): { slug: string; role: Bilingue; porteur: boolean }[]
