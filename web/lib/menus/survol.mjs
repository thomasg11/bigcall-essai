// L'état d'un menu déroulant de l'en-tête, sans DOM ni minuterie : une fonction pure, testée.
//   ferme   : fermé.
//   survol  : ouvert parce que la souris est dessus ; se ferme quand elle s'en va.
//   epingle : ouvert par un clic (souris, doigt ou clavier) ; seuls un nouveau clic, Échap, un clic
//             ailleurs ou l'ouverture d'un autre menu le ferment.
// Les délais d'intention (ouverture ≈ 100 ms, fermeture ≈ 280 ms) sont appliqués par le composant
// avant d'envoyer survolEntree / survolSortie.

export const ETATS_MENU = /** @type {const} */ (['ferme', 'survol', 'epingle'])
export const DELAI_OUVERTURE = 100
export const DELAI_FERMETURE = 280

/**
 * @param {'ferme' | 'survol' | 'epingle'} etat
 * @param {'survolEntree' | 'survolSortie' | 'clic' | 'echap' | 'clicAilleurs' | 'autreOuvert'} evenement
 * @returns {'ferme' | 'survol' | 'epingle'}
 */
export function suivant(etat, evenement) {
  if (!ETATS_MENU.includes(etat)) throw new Error(`Menu : état inconnu « ${etat} »`)
  switch (evenement) {
    case 'survolEntree':
      return etat === 'ferme' ? 'survol' : etat
    case 'survolSortie':
      return etat === 'survol' ? 'ferme' : etat
    case 'clic':
      // Un clic sur un menu ouvert au survol l'épingle au lieu de le refermer sous la souris.
      return etat === 'epingle' ? 'ferme' : 'epingle'
    case 'echap':
    case 'clicAilleurs':
    case 'autreOuvert':
      return 'ferme'
    default:
      throw new Error(`Menu : événement inconnu « ${evenement} »`)
  }
}

/** @param {'ferme' | 'survol' | 'epingle'} etat */
export const estOuvert = (etat) => etat !== 'ferme'
