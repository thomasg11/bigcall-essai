// La page d'un projet et celle d'une personne : ce qu'on affiche, calculé depuis les données, sans DOM.
import { ETAPES } from './valider.mjs'
import { compterParJour, memeCompte } from './calculs.mjs'

// --- « Ce qu'il faut réussir » : une tuile pour l'objectif, une par garde-fou ---------------------------
// L'objectif dit ce qu'on cherche à réduire ; chaque garde-fou, ce qu'on n'a pas le droit d'aggraver, par
// zone (aucune zone) ou au total. Le nombre de tuiles suit la charte.
export function tuilesCharte(charte) {
  if (!charte || typeof charte !== 'object' || !charte.objectif) throw new Error('tuilesCharte : charte sans objectif')
  const { objectif } = charte
  const gardeFous = Array.isArray(charte.gardeFous) ? charte.gardeFous : []
  return [
    { genre: 'objectif', mesure: objectif.mesure, portee: objectif.zone === '*' ? 'total' : 'zone', sens: objectif.sens },
    ...gardeFous.map((g) => {
      if (g.portee !== 'zone' && g.portee !== 'total') throw new Error(`tuilesCharte : portée inconnue « ${g.portee} »`)
      return { genre: 'garde_fou', mesure: g.mesure, portee: g.portee, sens: 'pas_plus' }
    }),
  ]
}

// --- « Ce que tu peux faire maintenant » ------------------------------------------------------------------
// Trois actions réelles, honnêtes sur l'état du projet : préparer son agent (la consigne existe dès que la
// charte existe ; sans dépôt public, c'est un aperçu), suivre (le flux existe toujours), rejoindre (ouvert
// seulement si le dépôt est public et le défi ouvert ; sinon on dit ce qui manque).
export function actionsProjet({ charte, depot }) {
  const raison = !depot ? 'depot' : !charte ? 'charte' : !charte.signee ? 'signature' : !charte.ouvert ? 'ouverture' : null
  return [
    { cle: 'agent', etat: !charte ? 'absent' : depot ? 'disponible' : 'apercu' },
    { cle: 'suivre', etat: 'disponible' },
    { cle: 'rejoindre', etat: raison === null ? 'disponible' : 'attente', raison },
  ]
}

// --- « Où on en est » : ce qui manque pour passer à l'étape suivante --------------------------------------
// La clé de l'étape en cours (« charte_signee » : il manque la signature), « suspens » si une question est
// ouverte sur cette étape, null quand tout est franchi.
export function manquePourSuivante(etapes, enSuspens) {
  const { courante } = etapes
  if (!Number.isInteger(courante) || courante < 0 || courante > ETAPES.length) throw new Error(`manquePourSuivante : étape « ${courante} »`)
  if (courante === ETAPES.length) return null
  if (enSuspens && ETAPES.indexOf(enSuspens.etape) === courante) return 'suspens'
  return ETAPES[courante]
}

// --- page d'une personne ----------------------------------------------------------------------------------
// Ses faits sur le site, rien d'autre : projets et rôles, entrées de journal qui portent son compte (les
// commits git ne sont pas reliés à un compte : on ne les lui attribue pas), règles admises, essais inscrits
// au registre (`inscrits`, vide sans registre), relevé daté. Le compte se compare sans tenir compte de la casse.
export function faitsPersonne(compte, { projets, fil, admis = [], releve, jours = 90, inscrits = [] }) {
  const sienne = (p) => p.participants.find((x) => memeCompte(x.compte, compte))
  const siens = projets.filter((p) => sienne(p) !== undefined)
  const essais = inscrits.filter((i) => memeCompte(i.auteur, compte))
  if (siens.length === 0 && essais.length === 0) throw new Error(`faitsPersonne : @${compte} n'est sur aucun projet ni au registre`)
  const entrees = fil.filter((n) => memeCompte(n.qui, compte))
  const joursEssais = essais.map((i) => new Date(i.quand).toISOString().slice(0, 10))
  const arrivee = (siens.length > 0 ? siens.map((p) => sienne(p).arrivee) : joursEssais).sort()[0]
  return {
    compte,
    arrivee,
    projets: siens.map((p) => ({ slug: p.slug, role: sienne(p).role })),
    decisions: entrees.filter((n) => n.type === 'decision'),
    entrees,
    reglesAdmises: admis.filter((a) => memeCompte(a, compte)).length,
    essais: essais.length,
    releve: compterParJour([...entrees.map((n) => n.date), ...joursEssais], releve, jours),
  }
}
