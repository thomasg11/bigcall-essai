// Les variables de construction du site, validées à la frontière (fonctions pures, testées par `npm test`).
// Lues par next.config.ts (chemin de base) et lib/depot.ts (dépôt public). Absentes ou vides, le site se
// construit comme avant : aucun sous-chemin, aucune adresse de dépôt. Voir README-construction.md.
//
// Écrit en JavaScript (types dans construction.d.mts) : next.config.ts l'importe, et la configuration
// est chargée par Node avant toute compilation du site.

import { compteValide } from './projets/valider.mjs'

export const VARIABLE_CHEMIN_DE_BASE = 'BASE_PATH'
export const VARIABLE_DEPOT = 'BIGCALL_DEPOT'

export class ConfigInvalide extends Error {
  constructor(variable, attendu) {
    super(`${variable} : ${attendu}`)
    this.name = 'ConfigInvalide'
  }
}

// Un nom de dépôt GitHub : lettres, chiffres, « . », « _ », « - », 100 caractères au plus, ni « . » ni « .. ».
const MOTIF_NOM = /^[A-Za-z0-9._-]{1,100}$/
const nomValide = (v) => MOTIF_NOM.test(v) && v !== '.' && v !== '..'

const montrer = (v) => JSON.stringify(String(v))

// Le sous-chemin d'hébergement. GitHub Pages sert un site de projet sous « /<nom-du-dépôt> » : un seul
// segment, avec sa barre initiale, sans barre finale. Absent ou vide : aucun sous-chemin.
export function lireCheminDeBase(valeur) {
  if (valeur === undefined || valeur === '') return ''
  const nom = typeof valeur === 'string' && valeur.startsWith('/') ? valeur.slice(1) : null
  if (nom === null || !nomValide(nom)) {
    throw new ConfigInvalide(VARIABLE_CHEMIN_DE_BASE, `forme « /nom-du-depot » attendue (un segment, sans « / » final), reçu ${montrer(valeur)}`)
  }
  return valeur
}

// L'adresse du dépôt public : https://github.com/<compte>/<dépôt>, rien d'autre (ni « .git », ni « / »
// final, ni sous-page). Absente ou vide : null, et le site dit que l'inscription viendra avec le dépôt.
export function lireDepot(valeur) {
  if (valeur === undefined || valeur === '') return null
  const prefixe = 'https://github.com/'
  const reste = typeof valeur === 'string' && valeur.startsWith(prefixe) ? valeur.slice(prefixe.length).split('/') : []
  const [compte, nom] = reste
  if (reste.length !== 2 || !compteValide(compte) || !nomValide(nom) || nom.toLowerCase().endsWith('.git')) {
    throw new ConfigInvalide(VARIABLE_DEPOT, `adresse « https://github.com/<compte>/<dépôt> » attendue, reçu ${montrer(valeur)}`)
  }
  return { compte, nom, chemin: `${compte}/${nom}`, url: `${prefixe}${compte}/${nom}` }
}

// --- liens vers le dépôt ---------------------------------------------------------------------------

const MOTIF_SLUG = /^[a-z0-9-]{1,60}$/

// Le formulaire « Rejoindre un projet » (.github/ISSUE_TEMPLATE/rejoindre.yml), le projet déjà choisi : un
// paramètre d'adresse portant l'identifiant du champ (« projet ») pré-remplit la liste déroulante.
export function lienRejoindre(depot, slug) {
  if (!MOTIF_SLUG.test(slug)) throw new Error(`lienRejoindre : projet ${montrer(slug)} invalide`)
  return `${depot.url}/issues/new?template=rejoindre.yml&projet=${slug}`
}

// Le mode d'emploi d'une soumission, sur la branche par défaut du dépôt (HEAD : aucun nom de branche supposé).
export function lienSoumettre(depot) {
  return `${depot.url}/blob/HEAD/soumissions/README.md`
}

// Le profil GitHub d'un @compte.
export function lienProfil(compte) {
  if (!compteValide(compte)) throw new Error(`lienProfil : compte ${montrer(compte)} invalide`)
  return `https://github.com/${compte}`
}
