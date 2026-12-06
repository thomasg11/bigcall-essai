export interface EntreeAtom {
  id: string
  titre: string
  resume: string | null
  lien: string
  jour: string
  auteur: string | null
}

export interface FluxAtom {
  id: string
  langue: string
  titre: string
  sousTitre: string
  lien: string
  lienSelf: string
  auteur: string
  jourParDefaut: string
  entrees: EntreeAtom[]
}

export function echapperXml(valeur: unknown): string
export function idStable(cle: string): string
export function horodatage(jour: string): string
export function construireAtom(flux: FluxAtom): string
