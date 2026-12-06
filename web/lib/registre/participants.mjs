// Les participants écrits par « Rejoindre un projet » sur la branche de données : `participants/<projet>.json`
// dans le dossier du registre (BIGCALL_REGISTRE), `{"participants": [...]}`, écrit par controle/adhesion.py.
// La liste part de celle de projets/<projet>/projet.json au premier ajout. Lecture stricte : un fichier
// ordinaire par projet existant (ni lien symbolique, ni autre nom), 1 Mio au plus comme côté Python, chaque
// participant de la forme de projet.json. Toute donnée douteuse fait échouer la construction en nommant le
// fichier. Testé par `npm test`.

import { closeSync, constants, fstatSync, lstatSync, openSync, readSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { ProjetInvalide, validerParticipants } from '../projets/valider.mjs'

export const DOSSIER_PARTICIPANTS = 'participants'
// TAILLE_MAX de controle/adhesion.py.
export const OCTETS_MAX = 1024 * 1024
const MOTIF_FICHIER = /^([a-z0-9]+(?:-[a-z0-9]+)*)\.json$/

export class ParticipantsInvalides extends Error {
  constructor(fichier, raison) {
    super(`Participants du registre : ${fichier} : ${raison}`)
    this.name = 'ParticipantsInvalides'
  }
}

function etat(chemin) {
  try {
    return lstatSync(chemin)
  } catch (erreur) {
    if (erreur && erreur.code === 'ENOENT') return null
    throw erreur
  }
}

// Les octets d'un fichier ordinaire, jamais à travers un lien, bornés à OCTETS_MAX.
function lireBorne(chemin, relatif) {
  let descripteur
  try {
    descripteur = openSync(chemin, constants.O_RDONLY | constants.O_NOFOLLOW)
  } catch (erreur) {
    if (erreur && erreur.code === 'ELOOP') throw new ParticipantsInvalides(relatif, 'lien symbolique refusé')
    throw new ParticipantsInvalides(relatif, `illisible (${erreur?.code ?? 'erreur inconnue'})`)
  }
  try {
    if (!fstatSync(descripteur).isFile()) throw new ParticipantsInvalides(relatif, 'un fichier ordinaire est attendu')
    const tampon = Buffer.alloc(OCTETS_MAX + 1)
    let lus = 0
    for (let n = -1; n !== 0 && lus <= OCTETS_MAX; lus += n) n = readSync(descripteur, tampon, lus, tampon.length - lus, null)
    if (lus > OCTETS_MAX) throw new ParticipantsInvalides(relatif, `fichier trop gros (plus de ${OCTETS_MAX} octets)`)
    return tampon.subarray(0, lus)
  } finally {
    closeSync(descripteur)
  }
}

function lireFichier(dossier, entree, projetsConnus) {
  const relatif = `${DOSSIER_PARTICIPANTS}/${entree.name}`
  if (entree.isSymbolicLink()) throw new ParticipantsInvalides(relatif, 'lien symbolique refusé')
  if (!entree.isFile()) throw new ParticipantsInvalides(relatif, 'un fichier ordinaire est attendu')
  const nom = MOTIF_FICHIER.exec(entree.name)
  if (!nom) throw new ParticipantsInvalides(relatif, 'nom attendu : <projet>.json, en minuscules et tirets')
  const projet = nom[1]
  if (!projetsConnus.includes(projet)) throw new ParticipantsInvalides(relatif, `projet inconnu (aucun projets/${projet}/projet.json)`)
  let brut
  try {
    brut = JSON.parse(lireBorne(path.join(dossier, entree.name), relatif).toString('utf8'))
  } catch (erreur) {
    if (erreur instanceof ParticipantsInvalides) throw erreur
    throw new ParticipantsInvalides(relatif, 'pas du JSON valide')
  }
  try {
    return { projet, participants: validerParticipants(brut, relatif) }
  } catch (erreur) {
    if (erreur instanceof ProjetInvalide) throw new ParticipantsInvalides(relatif, `forme inattendue. ${erreur.message}`)
    throw erreur
  }
}

// Rend [{ projet, participants }], projets dans l'ordre des noms de fichiers. Sans dossier participants/,
// une liste vide : le site est celui d'avant.
export function lireParticipants(dossierRegistre, { projetsConnus }) {
  const dossier = path.join(dossierRegistre, DOSSIER_PARTICIPANTS)
  const infos = etat(dossier)
  if (infos === null) return []
  if (infos.isSymbolicLink()) throw new ParticipantsInvalides(DOSSIER_PARTICIPANTS, 'lien symbolique refusé : un dossier ordinaire est attendu')
  if (!infos.isDirectory()) throw new ParticipantsInvalides(DOSSIER_PARTICIPANTS, 'un dossier est attendu')
  return readdirSync(dossier, { withFileTypes: true })
    .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
    .map((entree) => lireFichier(dossier, entree, projetsConnus))
}
