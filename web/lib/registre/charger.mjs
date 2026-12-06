// Le câblage de la variable BIGCALL_REGISTRE : de la variable au dossier, puis au registre des essais et aux
// participants écrits par « Rejoindre un projet ». Les entrées (variables, dossier courant, dossier des
// défis) sont passées en paramètre pour être testées sur un dossier temporaire (`npm test`) ; lire.ts y
// ajoute process.env, process.cwd() et un cache.

import { existsSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { lireDossier } from './dossier.mjs'
import { lireParticipants } from './participants.mjs'

export const VARIABLE_REGISTRE = 'BIGCALL_REGISTRE'

// Le dossier du registre (relatif au dossier courant, web/, ou absolu), ou null : variable absente ou vide.
export function dossierRegistre(env, cwd) {
  const valeur = env[VARIABLE_REGISTRE]
  return valeur ? path.resolve(cwd, valeur) : null
}

// Les défis connus : les dossiers de defis/ qui ont une charte.
export function defisConnus(defisDir) {
  if (!existsSync(defisDir)) return []
  return readdirSync(defisDir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && existsSync(path.join(defisDir, d.name, 'charte.json')))
    .map((d) => d.name)
    .sort()
}

// Le registre des essais, ou null sans variable. Dossier introuvable ou entrée douteuse : erreur.
export function chargerRegistre({ env, cwd, defisDir }) {
  const dossier = dossierRegistre(env, cwd)
  return dossier === null ? null : lireDossier(dossier, { defisConnus: defisConnus(defisDir) })
}

// Les participants de la branche de données, [] sans variable ou sans dossier participants/.
export function chargerParticipants({ env, cwd, projetsConnus }) {
  const dossier = dossierRegistre(env, cwd)
  return dossier === null ? [] : lireParticipants(dossier, { projetsConnus })
}
