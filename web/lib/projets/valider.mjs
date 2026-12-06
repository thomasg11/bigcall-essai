// Validation, à la frontière, des fichiers du dossier projets/ : projets/<slug>/projet.json,
// projets/<slug>/journal.json et projets/journal.json (nouvelles qui concernent tout le site).
// Fonctions pures : elles rendent une copie vérifiée ou lèvent ProjetInvalide avec le chemin exact de la
// clé fautive. Écrit en JavaScript (types dans valider.d.mts) pour être testé par `node --test`.

export class ProjetInvalide extends Error {
  constructor(chemin, attendu) {
    super(`${chemin} : ${attendu}`)
    this.name = 'ProjetInvalide'
  }
}

export const LANGUES = ['fr', 'en']
export const TYPES_PROJET = ['mesurable']
export const ETAPES = ['probleme', 'simulateur', 'charte_redigee', 'charte_signee', 'ouvert', 'premiere_regle', 'vote']
// Les arrivées ne s'écrivent pas dans un journal : elles se lisent dans les participants.
export const TYPES_NOUVELLE = ['decision', 'cap', 'etape']
const TYPES_AVEC_AUTEUR = ['decision', 'cap']

const CLES_PROJET = ['slug', 'ordre', 'type', 'titre', 'probleme', 'resume', 'defi', 'en_suspens', 'participants']
const CLES_PARTICIPANT = ['compte', 'role', 'arrivee']
const CLES_SUSPENS = ['etape', ...LANGUES]
const CLES_NOUVELLE = ['date', 'ordre', 'type', 'qui', 'titre', 'detail']
const MOTIF_SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
// Un @compte GitHub : lettres, chiffres, tirets simples, 39 caractères au plus.
const MOTIF_COMPTE = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/
const MOTIF_DATE = /^\d{4}-\d{2}-\d{2}$/

// --- briques --------------------------------------------------------------------------------------

const estObjet = (v) => typeof v === 'object' && v !== null && !Array.isArray(v)

function objet(v, chemin, cles) {
  if (!estObjet(v)) throw new ProjetInvalide(chemin, 'objet attendu')
  for (const cle of Object.keys(v)) {
    if (!cles.includes(cle)) throw new ProjetInvalide(`${chemin}.${cle}`, `clé inattendue (permises : ${cles.join(', ')})`)
  }
  for (const cle of cles) {
    if (!(cle in v)) throw new ProjetInvalide(`${chemin}.${cle}`, 'clé manquante')
  }
  return v
}

function texte(v, chemin) {
  if (typeof v !== 'string' || v.trim() === '') throw new ProjetInvalide(chemin, 'texte non vide attendu')
  return v
}

function motif(v, chemin, regle, attendu) {
  if (typeof v !== 'string' || !regle.test(v)) throw new ProjetInvalide(chemin, attendu)
  return v
}

function entierPositif(v, chemin) {
  if (!Number.isInteger(v) || v < 0) throw new ProjetInvalide(chemin, 'entier positif ou nul attendu')
  return v
}

function parmi(v, chemin, valeurs) {
  if (!valeurs.includes(v)) throw new ProjetInvalide(chemin, `une valeur parmi : ${valeurs.join(', ')}`)
  return v
}

function date(v, chemin) {
  motif(v, chemin, MOTIF_DATE, 'date AAAA-MM-JJ attendue')
  const jour = new Date(`${v}T00:00:00Z`)
  if (Number.isNaN(jour.getTime()) || jour.toISOString().slice(0, 10) !== v) throw new ProjetInvalide(chemin, 'date réelle attendue')
  return v
}

// Un texte dans chaque langue du site, ni plus ni moins.
function bilingue(v, chemin) {
  const o = objet(v, chemin, LANGUES)
  return Object.fromEntries(LANGUES.map((l) => [l, texte(o[l], `${chemin}.${l}`)]))
}

// Un @compte GitHub (sans « @ ») : il sert aussi de segment d'adresse pour la page d'une personne.
export const compteValide = (v) => typeof v === 'string' && MOTIF_COMPTE.test(v)
const compte = (v, chemin) => motif(v, chemin, MOTIF_COMPTE, '@compte GitHub attendu, sans « @ »')

// --- projet.json ----------------------------------------------------------------------------------

function participant(v, chemin) {
  const p = objet(v, chemin, CLES_PARTICIPANT)
  return { compte: compte(p.compte, `${chemin}.compte`), role: bilingue(p.role, `${chemin}.role`), arrivee: date(p.arrivee, `${chemin}.arrivee`) }
}

function enSuspens(v, chemin) {
  if (v === null) return null
  const s = objet(v, chemin, CLES_SUSPENS)
  return {
    etape: parmi(s.etape, `${chemin}.etape`, ETAPES),
    ...Object.fromEntries(LANGUES.map((l) => [l, texte(s[l], `${chemin}.${l}`)])),
  }
}

// Une liste de participants, chacun une seule fois (même écriture du compte).
function listeParticipants(v, chemin) {
  if (!Array.isArray(v)) throw new ProjetInvalide(chemin, 'liste attendue')
  const participants = v.map((x, i) => participant(x, `${chemin}[${i}]`))
  participants.forEach((x, i) => {
    if (participants.findIndex((y) => y.compte === x.compte) !== i) {
      throw new ProjetInvalide(`${chemin}[${i}].compte`, `@${x.compte} figure deux fois`)
    }
  })
  return participants
}

// Valide un fichier participants/<projet>.json de la branche de données (écrit par controle/adhesion.py :
// `{"participants": [...]}`, chaque participant de la même forme que dans projet.json). `fichier` sert au
// message d'erreur (ex. « participants/energie.json »).
export function validerParticipants(brut, fichier) {
  const o = objet(brut, fichier, ['participants'])
  return listeParticipants(o.participants, `${fichier}.participants`)
}

// Valide projets/<dossier>/projet.json. Le slug doit être le nom du dossier.
export function validerProjet(brut, dossier) {
  const chemin = `projets/${dossier}/projet.json`
  const p = objet(brut, chemin, CLES_PROJET)
  const slug = motif(p.slug, `${chemin}.slug`, MOTIF_SLUG, 'slug en minuscules et tirets attendu')
  if (slug !== dossier) throw new ProjetInvalide(`${chemin}.slug`, `doit être le nom du dossier (« ${dossier} »)`)
  const participants = listeParticipants(p.participants, `${chemin}.participants`)
  return {
    slug,
    ordre: entierPositif(p.ordre, `${chemin}.ordre`),
    type: parmi(p.type, `${chemin}.type`, TYPES_PROJET),
    titre: bilingue(p.titre, `${chemin}.titre`),
    // Ce qui est en jeu pour des gens, en une phrase : le titre de la page du projet.
    probleme: bilingue(p.probleme, `${chemin}.probleme`),
    resume: bilingue(p.resume, `${chemin}.resume`),
    defi: p.defi === null ? null : motif(p.defi, `${chemin}.defi`, MOTIF_SLUG, 'nom de défi (dossier de defis/) ou null attendu'),
    enSuspens: enSuspens(p.en_suspens, `${chemin}.en_suspens`),
    participants,
  }
}

// --- journal.json ---------------------------------------------------------------------------------

function nouvelle(v, chemin) {
  const n = objet(v, chemin, CLES_NOUVELLE)
  const type = parmi(n.type, `${chemin}.type`, TYPES_NOUVELLE)
  const qui = n.qui === null ? null : compte(n.qui, `${chemin}.qui`)
  if (qui === null && TYPES_AVEC_AUTEUR.includes(type)) {
    throw new ProjetInvalide(`${chemin}.qui`, 'une décision ou un changement de cap dit qui l\'a pris (@compte)')
  }
  return {
    date: date(n.date, `${chemin}.date`),
    ordre: entierPositif(n.ordre, `${chemin}.ordre`),
    type,
    qui,
    titre: bilingue(n.titre, `${chemin}.titre`),
    detail: n.detail === null ? null : bilingue(n.detail, `${chemin}.detail`),
  }
}

// Valide un journal. `fichier` sert seulement au message d'erreur (ex. « projets/energie/journal.json »).
export function validerJournal(brut, fichier) {
  const j = objet(brut, fichier, ['nouvelles'])
  if (!Array.isArray(j.nouvelles)) throw new ProjetInvalide(`${fichier}.nouvelles`, 'liste attendue')
  return j.nouvelles.map((x, i) => nouvelle(x, `${fichier}.nouvelles[${i}]`))
}

// Chaque auteur cité dans un journal doit être participant d'au moins un projet.
export function verifierAuteurs(journaux, projets) {
  const connus = new Set(projets.flatMap((p) => p.participants.map((x) => x.compte)))
  for (const { fichier, nouvelles } of journaux) {
    nouvelles.forEach((n, i) => {
      if (n.qui !== null && !connus.has(n.qui)) {
        throw new ProjetInvalide(`${fichier}.nouvelles[${i}].qui`, `@${n.qui} n'est participant d'aucun projet`)
      }
    })
  }
}
