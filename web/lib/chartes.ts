import { readFileSync } from 'node:fs'
import path from 'node:path'

// Lu à la construction, côté serveur. Le dossier web/ est à la racine du dépôt.
const DEFIS_DIR = path.join(process.cwd(), '..', 'defis')

export interface GardeFou {
  nom: string
  mesure: string
  portee: string
}

export interface Charte {
  defi: string
  titre: string
  version: string
  ouvert: boolean
  signeePar: string | null
  objectif: { mesure: string; zone: string; sens: string; agregat: string }
  gardeFous: GardeFou[]
  priorites: string[]
  refus: string | null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function text(source: Record<string, unknown>, key: string, file: string): string {
  const value = source[key]
  if (typeof value !== 'string' || value === '') {
    throw new Error(`${file} : « ${key} » doit être un texte non vide`)
  }
  return value
}

function parseGardeFou(raw: unknown, file: string): GardeFou {
  if (!isRecord(raw)) throw new Error(`${file} : garde-fou mal formé`)
  return { nom: text(raw, 'nom', file), mesure: text(raw, 'mesure', file), portee: text(raw, 'portee', file) }
}

export function parseCharte(raw: unknown, file: string): Charte {
  if (!isRecord(raw)) throw new Error(`${file} : la charte doit être un objet`)
  const { ouvert, signee_par: signee, objectif, garde_fous: gardeFous, priorites, refus } = raw
  if (typeof ouvert !== 'boolean') throw new Error(`${file} : « ouvert » doit être vrai ou faux`)
  if (signee !== null && typeof signee !== 'string') throw new Error(`${file} : « signee_par » mal formé`)
  if (!isRecord(objectif)) throw new Error(`${file} : « objectif » mal formé`)
  if (!Array.isArray(gardeFous)) throw new Error(`${file} : « garde_fous » doit être une liste`)
  if (!Array.isArray(priorites) || !priorites.every((p) => typeof p === 'string')) {
    throw new Error(`${file} : « priorites » doit être une liste de textes`)
  }
  if (refus !== undefined && refus !== null && typeof refus !== 'string') throw new Error(`${file} : « refus » mal formé`)
  return {
    defi: text(raw, 'defi', file),
    titre: text(raw, 'titre', file),
    version: text(raw, 'version', file),
    ouvert,
    signeePar: signee === '' ? null : signee,
    objectif: {
      mesure: text(objectif, 'mesure', file),
      zone: text(objectif, 'zone', file),
      sens: text(objectif, 'sens', file),
      agregat: text(objectif, 'agregat', file),
    },
    gardeFous: gardeFous.map((g) => parseGardeFou(g, file)),
    priorites: [...priorites],
    refus: refus || null,
  }
}

// La charte d'un défi, ou null si le défi n'en a pas encore (fichier absent).
export function lireCharte(defi: string): Charte | null {
  const file = path.join(DEFIS_DIR, defi, 'charte.json')
  let contenu: string
  try {
    contenu = readFileSync(file, 'utf8')
  } catch (erreur: unknown) {
    if (erreur instanceof Error && 'code' in erreur && erreur.code === 'ENOENT') return null
    throw erreur
  }
  return parseCharte(JSON.parse(contenu), `defis/${defi}/charte.json`)
}

// Le simulateur du défi est-il écrit ?
export function aUnSimulateur(defi: string): boolean {
  try {
    readFileSync(path.join(DEFIS_DIR, defi, 'simulateur.py'))
    return true
  } catch {
    return false
  }
}
