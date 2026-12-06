// Types de charger.mjs.
import type { Registre } from './registre.mjs'
import type { ParticipantsDuRegistre } from './participants.mjs'

type Env = Readonly<Record<string, string | undefined>>

export const VARIABLE_REGISTRE: 'BIGCALL_REGISTRE'
export function dossierRegistre(env: Env, cwd: string): string | null
export function defisConnus(defisDir: string): string[]
export function chargerRegistre(entree: { env: Env; cwd: string; defisDir: string }): Registre | null
export function chargerParticipants(entree: { env: Env; cwd: string; projetsConnus: readonly string[] }): ParticipantsDuRegistre[]
