export type EtatMenu = 'ferme' | 'survol' | 'epingle'
export type EvenementMenu = 'survolEntree' | 'survolSortie' | 'clic' | 'echap' | 'clicAilleurs' | 'autreOuvert'
export const ETATS_MENU: readonly EtatMenu[]
export const DELAI_OUVERTURE: number
export const DELAI_FERMETURE: number
export function suivant(etat: EtatMenu, evenement: EvenementMenu): EtatMenu
export function estOuvert(etat: EtatMenu): boolean
