// Types de dossier.mjs.
import type { Registre } from './registre.mjs'

export const FICHIER_JOURNAL: 'registre.jsonl'
export function lireDossier(dossier: string, options: { defisConnus: readonly string[] }): Registre
