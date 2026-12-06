import { existsSync, readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { aUnSimulateur, lireCharte, type Charte } from '@/lib/chartes'
import { lireParticipantsDuRegistre, lireRegistre } from '@/lib/registre/lire'
import { inscrits as essaisInscrits, type Inscrit } from '@/lib/registre/registre.mjs'
import { lireResultats } from '@/lib/resultats/lire'
import type { DefiResultats } from '@/lib/resultats/valider.mjs'
import { activite } from './activite'
import {
  arrivees, avecParticipantsDuRegistre, compteurs, etapesDuProjet, personnes, trierFil,
  type Compteurs, type EtatEtapes, type NouvelleFil, type Personne, type PointActivite,
} from './calculs.mjs'
import { type Soutien, validerSoutiens } from './soutiens.mjs'
import { ProjetInvalide, validerJournal, validerProjet, verifierAuteurs, type Nouvelle, type Projet } from './valider.mjs'

// Tout le tableau de bord, lu une fois à la construction dans projets/, defis/, l'historique git et, s'il
// est fourni, le registre des essais (BIGCALL_REGISTRE).

const PROJETS_DIR = path.join(process.cwd(), '..', 'projets')

export interface ProjetVue {
  projet: Projet
  charte: Charte | null
  etapes: EtatEtapes
  activite: PointActivite[] | null
  resultats: DefiResultats | null
}

export interface Tableau {
  releve: string
  projets: ProjetVue[]
  fil: NouvelleFil[]
  compteurs: Compteurs
  personnes: Personne[]
  // Les auteurs des règles admises (une entrée par règle) : les entrées « promue » du registre des essais
  // s'il est fourni (BIGCALL_REGISTRE), sinon les verdicts des données des résultats.
  admis: string[]
  // Tous les essais inscrits au registre, vide sans registre.
  inscrits: Inscrit[]
  soutiens: Soutien[]
}

function lireJson(fichier: string): unknown {
  const chemin = path.join(PROJETS_DIR, fichier)
  try {
    return JSON.parse(readFileSync(chemin, 'utf8'))
  } catch (erreur: unknown) {
    const detail = erreur instanceof Error ? erreur.message : 'erreur inconnue'
    throw new Error(`Tableau de bord : projets/${fichier} illisible (${detail})`)
  }
}

// Une forme inattendue fait échouer la construction, avec le chemin de la clé fautive.
function valider<T>(lire: () => T): T {
  try {
    return lire()
  } catch (erreur: unknown) {
    if (erreur instanceof ProjetInvalide) throw new Error(`Tableau de bord : forme inattendue. ${erreur.message}.`)
    throw erreur
  }
}

function lireProjets(): { projets: Projet[]; journaux: { fichier: string; nouvelles: Nouvelle[]; projet: string | null }[] } {
  const dossiers = readdirSync(PROJETS_DIR, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name)
  const projets = dossiers
    .map((d) => valider(() => validerProjet(lireJson(`${d}/projet.json`), d)))
    .sort((a, b) => a.ordre - b.ordre || a.slug.localeCompare(b.slug))
  const journaux: { fichier: string; nouvelles: Nouvelle[]; projet: string | null }[] = projets.map((p) => {
    const fichier = `projets/${p.slug}/journal.json`
    return { fichier, projet: p.slug, nouvelles: valider(() => validerJournal(lireJson(`${p.slug}/journal.json`), fichier)) }
  })
  if (existsSync(path.join(PROJETS_DIR, 'journal.json'))) {
    const fichier = 'projets/journal.json'
    journaux.push({ fichier, projet: null, nouvelles: valider(() => validerJournal(lireJson('journal.json'), fichier)) })
  }
  valider(() => verifierAuteurs(journaux, projets))
  return { projets: avecRejoints(projets), journaux }
}

// Les personnes qui ont rejoint un projet par le formulaire : leur liste est écrite sur la branche de données
// (BIGCALL_REGISTRE/participants/<projet>.json), jamais dans projet.json. Elles s'ajoutent aux participants,
// donc aux cartes, à la page du projet, aux personnes, aux compteurs, aux arrivées et à « C'est mon compte ».
// Les auteurs des journaux restent vérifiés contre projet.json seul : la branche principale se suffit.
function avecRejoints(projets: Projet[]): Projet[] {
  return avecParticipantsDuRegistre(projets, lireParticipantsDuRegistre(projets.map((p) => p.slug)))
}

function vue(projet: Projet, defis: readonly DefiResultats[], releve: string): ProjetVue {
  const charte = projet.defi ? lireCharte(projet.defi) : null
  const resultats = defis.find((d) => d.nom === projet.defi) ?? null
  const aRegleAdmise = resultats !== null && (resultats.reference !== null || resultats.verdicts.some((v) => v.statut === 'promue'))
  const chemins = [`projets/${projet.slug}`, ...(projet.defi ? [`defis/${projet.defi}`] : [])]
  return {
    projet,
    charte,
    resultats,
    activite: activite(chemins, releve),
    etapes: etapesDuProjet({
      aSimulateur: projet.defi !== null && aUnSimulateur(projet.defi),
      charte,
      aRegleAdmise,
      enSuspens: projet.enSuspens,
    }),
  }
}

// projets/soutiens.json est facultatif : absent, la liste est vide (et la page le dit).
function lireSoutiens(): Soutien[] {
  if (!existsSync(path.join(PROJETS_DIR, 'soutiens.json'))) return []
  return valider(() => validerSoutiens(lireJson('soutiens.json')))
}

let cache: Tableau | null = null

export function lireTableau(): Tableau {
  if (cache) return cache
  const releve = new Date().toISOString().slice(0, 10)
  const { projets, journaux } = lireProjets()
  const lecture = lireResultats()
  const defis = lecture.etat === 'present' ? lecture.donnees.defis : []
  const registre = lireRegistre()
  const inscrits = essaisInscrits(registre)
  const admis = registre
    ? inscrits.filter((i) => i.statut === 'promue').map((i) => i.auteur)
    : defis.flatMap((d) => d.verdicts.filter((v) => v.statut === 'promue').map((v) => v.auteur))
  const fil = trierFil([...journaux.flatMap((j) => j.nouvelles.map((n) => ({ ...n, projet: j.projet }))), ...arrivees(projets)])
  cache = {
    releve,
    projets: projets.map((p) => vue(p, defis, releve)),
    fil,
    compteurs: compteurs(projets, fil),
    personnes: personnes(projets, fil, admis, inscrits),
    admis,
    inscrits,
    soutiens: lireSoutiens(),
  }
  return cache
}

export function projetVue(tableau: Tableau, slug: string): ProjetVue | null {
  return tableau.projets.find((v) => v.projet.slug === slug) ?? null
}
