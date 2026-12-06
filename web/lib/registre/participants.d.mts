// Types de participants.mjs.
import type { Participant } from '../projets/valider.mjs'

export interface ParticipantsDuRegistre {
  projet: string
  participants: Participant[]
}

export const DOSSIER_PARTICIPANTS: 'participants'
export const OCTETS_MAX: number

export class ParticipantsInvalides extends Error {
  constructor(fichier: string, raison: string)
}

export function lireParticipants(dossierRegistre: string, options: { projetsConnus: readonly string[] }): ParticipantsDuRegistre[]
