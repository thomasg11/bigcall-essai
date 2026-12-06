// Calculs purs du tableau de bord : étapes d'un projet, activité par jour, fil des nouvelles, compteurs.
// Rien n'est écrit à la main : tout part des fichiers validés, des chartes et de l'historique git.

import { ETAPES } from './valider.mjs'

// --- étapes ---------------------------------------------------------------------------------------

// Les conditions de chaque étape, dans l'ordre. Une étape n'est franchie que si toutes les précédentes le
// sont ; une question en suspens rouvre l'étape qu'elle nomme (et donc les suivantes).
export function etapesDuProjet({ aSimulateur, charte, aRegleAdmise, enSuspens }) {
  const conditions = {
    probleme: true,
    simulateur: aSimulateur,
    charte_redigee: charte !== null,
    charte_signee: charte !== null && charte.signeePar !== null,
    ouvert: charte !== null && charte.ouvert,
    premiere_regle: aRegleAdmise,
    vote: false, // le vote n'existe pas encore : aucune source ne peut le dire franchi
  }
  const franchies = []
  for (const etape of ETAPES) {
    const precedente = franchies.length === 0 || franchies[franchies.length - 1]
    franchies.push(precedente && conditions[etape] && enSuspens?.etape !== etape)
  }
  const courante = franchies.indexOf(false)
  return { franchies, courante: courante === -1 ? ETAPES.length : courante }
}

// --- activité -------------------------------------------------------------------------------------

const JOUR_MS = 86_400_000

function jourIso(ms) {
  return new Date(ms).toISOString().slice(0, 10)
}

// Les `jours` derniers jours jusqu'à `fin` inclus (AAAA-MM-JJ), du plus ancien au plus récent.
export function fenetre(fin, jours = 30) {
  const finMs = Date.parse(`${fin}T00:00:00Z`)
  if (Number.isNaN(finMs)) throw new Error(`fenetre : date de fin invalide « ${fin} »`)
  return Array.from({ length: jours }, (_, i) => jourIso(finMs - (jours - 1 - i) * JOUR_MS))
}

// Compte, pour chaque jour de la fenêtre, les dates (une par commit) qui tombent ce jour-là.
export function compterParJour(dates, fin, jours = 30) {
  const compte = new Map(fenetre(fin, jours).map((j) => [j, 0]))
  for (const d of dates) {
    if (compte.has(d)) compte.set(d, compte.get(d) + 1)
  }
  return [...compte].map(([jour, n]) => ({ jour, n }))
}

// Activité de plusieurs séries additionnées jour par jour (même fenêtre). null si une série manque.
export function additionner(series) {
  if (series.length === 0 || series.some((s) => s === null)) return null
  return series[0].map((point, i) => ({ jour: point.jour, n: series.reduce((t, s) => t + s[i].n, 0) }))
}

// --- fil des nouvelles ----------------------------------------------------------------------------

// Les arrivées se lisent dans les participants de chaque projet.
export function arrivees(projets) {
  return projets.flatMap((p) =>
    p.participants.map((x) => ({ date: x.arrivee, ordre: 0, type: 'arrivee', qui: x.compte, projet: p.slug, titre: null, detail: null })),
  )
}

// Du plus récent au plus ancien : date, puis ordre dans la journée ; à égalité, l'ordre des fichiers.
export function trierFil(nouvelles) {
  return nouvelles
    .map((n, i) => ({ n, i }))
    .sort((a, b) => b.n.date.localeCompare(a.n.date) || b.n.ordre - a.n.ordre || a.i - b.i)
    .map(({ n }) => n)
}

// --- compteurs ------------------------------------------------------------------------------------

// Les participants se comptent comme sur la page Personnes : une fois par compte, sans tenir compte de la casse.
export function compteurs(projets, fil) {
  const comptes = new Set(projets.flatMap((p) => p.participants.map((x) => cleCompte(x.compte))))
  return {
    projets: projets.length,
    participants: comptes.size,
    decisions: fil.filter((n) => n.type === 'decision').length,
  }
}

// Un @compte GitHub ne tient pas compte de la casse : c'est la clé qui réunit une même personne.
export const cleCompte = (compte) => compte.toLowerCase()
export const memeCompte = (a, b) => typeof a === 'string' && typeof b === 'string' && cleCompte(a) === cleCompte(b)

// --- participants venus de « Rejoindre un projet » --------------------------------------------------

// Les projets avec, en fin de liste, les participants lus sur la branche de données
// (`ajouts` : [{ projet, participants }]) qui n'y sont pas encore, sans tenir compte de la casse. Ceux de
// projet.json (porteur compris) gardent leur écriture, leur rôle et leur date. Rien n'est modifié en place.
export function avecParticipantsDuRegistre(projets, ajouts) {
  return projets.map((p) => {
    const candidats = ajouts.filter((a) => a.projet === p.slug).flatMap((a) => a.participants)
    const nouveaux = candidats.reduce((acc, x) => {
      const deja = [...p.participants, ...acc].some((y) => memeCompte(y.compte, x.compte))
      return deja ? acc : [...acc, x]
    }, [])
    return nouveaux.length === 0 ? p : { ...p, participants: [...p.participants, ...nouveaux] }
  })
}

// Le jour UTC (AAAA-MM-JJ) d'un instant ISO 8601 déjà validé.
const jourDe = (quand) => new Date(quand).toISOString().slice(0, 10)

// Les fiches des participants des projets, une par compte (sans tenir compte de la casse) ; l'écriture
// gardée est la première rencontrée.
function fichesParticipants(projets) {
  const parCle = new Map()
  for (const p of projets) {
    for (const x of p.participants) {
      const avant = parCle.get(cleCompte(x.compte)) ?? { compte: x.compte, arrivee: x.arrivee, projets: [] }
      parCle.set(cleCompte(x.compte), {
        ...avant,
        arrivee: x.arrivee < avant.arrivee ? x.arrivee : avant.arrivee,
        projets: [...avant.projets, { slug: p.slug, role: x.role, arrivee: x.arrivee }],
      })
    }
  }
  return parCle
}

// Les auteurs d'essais qui ne participent à aucun projet : leur arrivée est le jour de leur premier essai.
function fichesInscrits(inscrits, dejaLa) {
  const parCle = new Map()
  for (const i of inscrits) {
    const cle = cleCompte(i.auteur)
    if (dejaLa.has(cle)) continue
    const jour = jourDe(i.quand)
    const avant = parCle.get(cle)
    parCle.set(cle, avant ? { ...avant, arrivee: jour < avant.arrivee ? jour : avant.arrivee } : { compte: i.auteur, arrivee: jour, projets: [] })
  }
  return parCle
}

// Les personnes, une fois chacune : les participants des projets, puis les auteurs d'essais inscrits au
// registre (`inscrits`, vide sans registre). Pour chacune, ses projets, ses décisions, ses règles admises
// (`admis` : l'auteur de chaque règle promue) et ses essais. On ne compte que des faits, jamais des points ;
// l'ordre est celui d'arrivée, jamais un classement.
export function personnes(projets, fil, admis = [], inscrits = []) {
  const participants = fichesParticipants(projets)
  const fiches = [...participants.values(), ...fichesInscrits(inscrits, participants).values()]
  return fiches
    .map((f) => ({
      ...f,
      decisions: fil.filter((n) => n.type === 'decision' && memeCompte(n.qui, f.compte)).length,
      reglesAdmises: admis.filter((a) => memeCompte(a, f.compte)).length,
      essais: inscrits.filter((i) => memeCompte(i.auteur, f.compte)).length,
    }))
    .sort((a, b) => a.arrivee.localeCompare(b.arrivee) || a.compte.localeCompare(b.compte))
}
