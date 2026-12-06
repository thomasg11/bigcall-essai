// Types de valider.mjs : la forme vérifiée des données de la page des résultats.

export type Sens = 'mieux' | 'pire' | 'égal'
export type StatutJuge = 'promue' | 'rejetée'

export interface CharteResultats {
  titre: string | null
  version: string
  signeePar: string | null
  objectif: { mesure: string; zone: string; sens: string; agregat: string } | null
  gardeFous: { nom: string; mesure: string; portee: string }[]
  priorites: string[]
  refus: string | null
}

export interface CaseBilan {
  reference: number | null
  candidat: number | null
  ecart: number | null
  sens: Sens | null
}

export interface LigneBilan {
  mesure: string
  zone: string | null
  total: boolean
  gardeFous: string[]
  cases: CaseBilan[]
}

export interface Lecture {
  scenarios: string[]
  objectif: (CaseBilan & { mesure: string; zone: string }) | null
  lignes: LigneBilan[]
}

export interface CedePublic {
  gardeFou: string
  zone: string
  scenario: string
  avant: number
  apres: number
}

export interface EtagePublic {
  admis: boolean
  motif: string
  cedes: CedePublic[]
  scenario: string | null
  jour: number | null
  raison: string | null
  aCandidat: boolean
}

export interface EtageCache {
  admis: boolean
  motif: string
  cedes: { gardeFou: string; zone: string }[]
  raison: string | null
}

export interface Verdict {
  statut: StatutJuge
  empreinte: string
  auteur: string
  quand: string
  reference: { empreinte: string | null; temoin: boolean }
  reproductible: boolean
  public: EtagePublic | null
  cache: EtageCache | null
  reserve: { admis: boolean } | null
  lecture: Lecture | null
}

export interface DefiResultats {
  nom: string
  ouvert: boolean
  epuise: boolean
  charte: CharteResultats
  reference: string | null
  credits: Record<string, number>
  compteurs: Record<string, number>
  verdicts: Verdict[]
}

export interface Donnees {
  defis: DefiResultats[]
}

export class DonneesInvalides extends Error {
  constructor(chemin: string, attendu: string)
}

export const STATUTS: readonly string[]
export const STATUTS_JUGES: readonly StatutJuge[]

export function validerDonnees(brut: unknown): Donnees
