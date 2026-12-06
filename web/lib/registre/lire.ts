import path from 'node:path'
import { VARIABLE_REGISTRE, chargerParticipants, chargerRegistre } from './charger.mjs'
import type { ParticipantsDuRegistre } from './participants.mjs'
import type { Registre } from './registre.mjs'

// Le registre des essais et les participants de « Rejoindre un projet », lus une fois à la construction.
// Leur dossier vient de la variable BIGCALL_REGISTRE (chemin relatif à web/ ou absolu) : un sous-dossier par
// défi avec son `registre.jsonl`, et `participants/<projet>.json`. Variable absente ou vide : ni registre ni
// participants, le site se construit comme avant. Dossier introuvable ou donnée douteuse : la construction
// échoue. Le câblage est dans charger.mjs (testé) ; ici, seulement l'environnement et le cache.
export { VARIABLE_REGISTRE }

const DEFIS_DIR = path.join(process.cwd(), '..', 'defis')

let cacheRegistre: { registre: Registre | null } | null = null

export function lireRegistre(): Registre | null {
  if (cacheRegistre) return cacheRegistre.registre
  const registre = chargerRegistre({ env: process.env, cwd: process.cwd(), defisDir: DEFIS_DIR })
  cacheRegistre = { registre }
  return registre
}

// Les participants ajoutés sur la branche de données, pour les projets de `projetsConnus` (les dossiers de
// projets/ qui ont un projet.json). Lus une fois.
let cacheParticipants: ParticipantsDuRegistre[] | null = null

export function lireParticipantsDuRegistre(projetsConnus: readonly string[]): ParticipantsDuRegistre[] {
  if (cacheParticipants) return cacheParticipants
  cacheParticipants = chargerParticipants({ env: process.env, cwd: process.cwd(), projetsConnus })
  return cacheParticipants
}
