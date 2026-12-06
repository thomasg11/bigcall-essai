// Cohérence entre la charte portée par les données des résultats (site/donnees.json, produit par
// « python3 -m moteur page ») et la charte du dépôt (defis/<défi>/charte.json). Fonctions pures.
//
// Les données sont un instantané : si la charte change sans qu'on les régénère, la page afficherait une
// ancienne version comme si elle était en vigueur. La construction doit donc échouer sur tout écart.

import { ecartsAvecResultats } from '../registre/registre.mjs'

export const COMMANDE_REGENERER = 'python3 -m moteur page'
const VARIABLE_REGISTRE = 'BIGCALL_REGISTRE'

// Les données de la page sont rassemblées depuis le registre par « python3 -m moteur page ». Avec un
// registre (`registre` non null), elles doivent concorder avec lui (essai inscrit après coup, fichier
// oublié) : sinon la construction échoue. `lecture` : { etat: 'absent' | 'present', fichier, donnees? }.
export function verifierAvecRegistre(lecture, registre) {
  if (!registre) return
  const ecarts = ecartsAvecResultats(registre, lecture.etat === 'present' ? lecture.donnees.defis : null)
  if (ecarts.length === 0) return
  throw new Error([
    `Page des résultats : ${lecture.fichier} ne concorde pas avec le registre des essais (${VARIABLE_REGISTRE}).`,
    ...ecarts.map((e) => `  - ${e}`),
    `Regénérer les données depuis la racine du dépôt, le registre copié dans resultats/ : « ${COMMANDE_REGENERER} ».`,
  ].join('\n'))
}

const CHAMPS_OBJECTIF = ['mesure', 'zone', 'sens', 'agregat']

const montrer = (v) => (v === null || v === undefined ? 'absent' : JSON.stringify(v))

// Liste des écarts, chacun « champ : données X, charte Y ». Vide si tout concorde.
// `donnees` : { version, signeePar, ouvert, objectif } tirés des résultats ; `fichier` : idem, du dépôt.
export function ecartsCharte(donnees, fichier) {
  const ecarts = []
  const comparer = (champ, a, b) => {
    if (a !== b) ecarts.push(`${champ} : données ${montrer(a)}, charte ${montrer(b)}`)
  }
  comparer('version', String(donnees.version ?? ''), String(fichier.version ?? ''))
  comparer('signee_par', donnees.signeePar ?? null, fichier.signeePar ?? null)
  comparer('ouvert', donnees.ouvert, fichier.ouvert)
  for (const champ of CHAMPS_OBJECTIF) {
    comparer(`objectif.${champ}`, donnees.objectif?.[champ] ?? null, fichier.objectif?.[champ] ?? null)
  }
  return ecarts
}

// Le message d'échec de construction : quel défi, quelles valeurs, quelle commande lancer.
export function messageEcart(defi, fichierDonnees, ecarts) {
  return [
    `Résultats périmés pour le défi « ${defi} » : ${fichierDonnees} ne porte pas la charte de defis/${defi}/charte.json.`,
    ...ecarts.map((e) => `  - ${e}`),
    `Régénérer les données depuis la racine du dépôt : ${COMMANDE_REGENERER}`,
  ].join('\n')
}
