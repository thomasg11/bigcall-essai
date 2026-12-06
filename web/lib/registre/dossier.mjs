// Lecture d'un dossier de registre : la même disposition que `resultats/` à la racine du dépôt, un
// sous-dossier par défi qui porte `registre.jsonl`. Le reste du dossier (verdicts, copies des règles
// promues, autres fichiers) n'est pas lu ici. Testé par `npm test`.

import { lstatSync, readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { LIMITES, RegistreInvalide, lireJournal } from './registre.mjs'

export const FICHIER_JOURNAL = 'registre.jsonl'
const MOTIF_DEFI = /^[a-z0-9-]{1,40}$/

function etat(chemin) {
  try {
    return lstatSync(chemin)
  } catch (erreur) {
    if (erreur && erreur.code === 'ENOENT') return null
    throw erreur
  }
}

function lireDefi(dossier, nom, defisConnus) {
  const relatif = `${nom}/${FICHIER_JOURNAL}`
  const fichier = path.join(dossier, nom, FICHIER_JOURNAL)
  const infos = etat(fichier)
  if (infos === null) return null
  if (!MOTIF_DEFI.test(nom) || !defisConnus.includes(nom)) throw new RegistreInvalide(relatif, `défi inconnu (aucun defis/${nom}/charte.json)`)
  if (!infos.isFile()) throw new RegistreInvalide(relatif, 'un fichier ordinaire est attendu (ni lien symbolique, ni dossier)')
  if (infos.size > LIMITES.octetsParFichier) throw new RegistreInvalide(relatif, `fichier trop gros (plus de ${LIMITES.octetsParFichier} octets)`)
  return lireJournal(readFileSync(fichier, 'utf8'), nom, relatif)
}

// Rend { defis: [{ nom, entrees }] }, défis dans l'ordre des noms. Un dossier sans aucun journal donne un
// registre vide. Un dossier introuvable est une erreur : la variable de construction le nomme exprès.
export function lireDossier(dossier, { defisConnus }) {
  const infos = etat(dossier)
  if (infos === null) throw new RegistreInvalide(dossier, 'dossier introuvable')
  if (infos.isSymbolicLink()) throw new RegistreInvalide(dossier, 'lien symbolique refusé : donner le chemin du dossier lui-même')
  if (!infos.isDirectory()) throw new RegistreInvalide(dossier, 'un dossier est attendu (ce chemin n’est pas un dossier)')
  const contenu = readdirSync(dossier, { withFileTypes: true })
  const lien = contenu.find((d) => d.isSymbolicLink())
  if (lien) throw new RegistreInvalide(lien.name, 'lien symbolique refusé : un fichier ordinaire ou un dossier est attendu')
  const noms = contenu
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort()
  return { defis: noms.map((nom) => lireDefi(dossier, nom, defisConnus)).filter((d) => d !== null) }
}
