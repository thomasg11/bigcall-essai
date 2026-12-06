import { readFileSync } from 'node:fs'
import path from 'node:path'
import { lireCharte } from '@/lib/chartes'
import { lireRegistre } from '@/lib/registre/lire'
import { COMMANDE_REGENERER, ecartsCharte, messageEcart, verifierAvecRegistre } from './coherence.mjs'
import { type DefiResultats, type Donnees, validerDonnees } from './valider.mjs'

// Chemin des données, lu à la construction. Par défaut, ../site/donnees.json relatif à web/.
export const VARIABLE_DONNEES = 'RESULTATS_DONNEES'
const PAR_DEFAUT = path.join('..', 'site', 'donnees.json')

export type Lecture =
  | { etat: 'absent'; fichier: string }
  | { etat: 'present'; fichier: string; donnees: Donnees }

export function cheminDonnees(): string {
  return path.resolve(process.cwd(), process.env[VARIABLE_DONNEES] || PAR_DEFAUT)
}

// Fichier absent : la page le dit, la construction continue. Fichier illisible ou de forme inattendue :
// la construction échoue avec le chemin du champ fautif, plutôt que d'afficher n'importe quoi.
// Avec un registre des essais (BIGCALL_REGISTRE), les données doivent dire la même chose que lui.
// La vérification elle-même est verifierAvecRegistre (coherence.mjs, testée sur un dossier temporaire).
export function lireResultats(): Lecture {
  const lecture = lireFichier()
  verifierAvecRegistre(lecture, lireRegistre())
  return lecture
}

function lireFichier(): Lecture {
  const fichier = cheminDonnees()
  let contenu: string
  try {
    contenu = readFileSync(fichier, 'utf8')
  } catch (erreur: unknown) {
    if (erreur instanceof Error && 'code' in erreur && erreur.code === 'ENOENT') return { etat: 'absent', fichier }
    throw new Error(`Page des résultats : ${fichier} illisible (${erreur instanceof Error ? erreur.message : 'erreur inconnue'})`)
  }
  let brut: unknown
  try {
    brut = JSON.parse(contenu)
  } catch {
    throw new Error(`Page des résultats : ${fichier} n'est pas du JSON valide`)
  }
  let donnees: Donnees
  try {
    donnees = validerDonnees(brut)
  } catch (erreur: unknown) {
    const detail = erreur instanceof Error ? erreur.message : 'forme inattendue'
    throw new Error(`Page des résultats : ${fichier} a une forme inattendue. ${detail}. Regénérer avec « ${COMMANDE_REGENERER} ».`)
  }
  return { etat: 'present', fichier, donnees: { defis: donnees.defis.map((d) => avecCharteDuDepot(d, fichier)) } }
}

// La charte affichée vient du fichier de charte, jamais de l'instantané des résultats. Si les deux
// divergent (version, signature, ouverture, objectif), la construction échoue : les verdicts, compteurs et
// référence de l'instantané ont été produits sous une autre charte.
function avecCharteDuDepot(defi: DefiResultats, fichierDonnees: string): DefiResultats {
  const charte = lireCharte(defi.nom)
  if (!charte) return defi
  const ecarts = ecartsCharte({ ...defi.charte, ouvert: defi.ouvert }, charte)
  if (ecarts.length > 0) throw new Error(messageEcart(defi.nom, fichierDonnees, ecarts))
  const { titre, version, signeePar, objectif, gardeFous, priorites, refus } = charte
  return { ...defi, ouvert: charte.ouvert, charte: { titre, version, signeePar, objectif, gardeFous, priorites, refus } }
}
