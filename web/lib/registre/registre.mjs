// Le registre des essais vu par le site. Fonctions pures, testées par `npm test`.
//
// Le registre est écrit par le moteur (moteur/registre.py) : une ligne JSON par essai dans
// `<défi>/registre.jsonl`, champs `quand, auteur, empreinte, parent, statut, version_charte`, plus `regle`
// pour une règle promue. Le site le valide plus strictement que le moteur (l'auteur sert d'adresse de page :
// un @compte GitHub), et ne garde que ce qu'il montre. Toute entrée douteuse fait échouer la construction :
// mieux vaut pas de site qu'un site qui affiche une donnée douteuse.
//
// Statut `écartée` : « jugée, non retenue : la pull request avait changé avant l'écriture ». Écrit seulement
// par le contrôle d'écriture sur GitHub, jamais par le moteur. C'est un essai (compté au quota et au doublon),
// pas une règle conforme : ni verdict publié, ni crédit, ni référence, ni copie de la règle. Elle compte au
// quota du jour, mais ne fait pas doublon : une même empreinte peut être écartée puis jugée.

import { compteValide } from '../projets/valider.mjs'

export const STATUTS = ['promue', 'rejetée', 'forme', 'doublon', 'quota', 'écartée']
export const STATUTS_JUGES = ['promue', 'rejetée']
// Comptent au quota du jour (moteur/registre.py, STATUTS_QUOTA). Doublon : STATUTS_JUGES seulement.
export const STATUTS_QUOTA = ['promue', 'rejetée', 'écartée']
const CHAMPS = ['quand', 'auteur', 'empreinte', 'parent', 'statut', 'version_charte']
const CHAMP_REGLE = 'regle'

export const LIMITES = { octetsParFichier: 5 * 1024 * 1024, caracteresParLigne: 1024 }

const MOTIF_EMPREINTE = /^[0-9a-f]{64}$/
const MOTIF_VERSION = /^(?:[0-9]{1,6}(?:\.[0-9]{1,6}){0,3})?$/
const MOTIF_QUAND = /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/

export class RegistreInvalide extends Error {
  constructor(ou, raison) {
    super(`Registre des essais : ${ou} : ${raison}`)
    this.name = 'RegistreInvalide'
  }
}

const estObjet = (v) => typeof v === 'object' && v !== null && !Array.isArray(v)

function exiger(condition, ou, raison) {
  if (!condition) throw new RegistreInvalide(ou, raison)
}

// Une date réelle avec fuseau horaire (ISO 8601, comme `datetime.isoformat()`).
function quandValide(v) {
  const m = typeof v === 'string' ? MOTIF_QUAND.exec(v) : null
  if (!m) return false
  const jour = new Date(`${m[1]}T00:00:00Z`)
  return !Number.isNaN(jour.getTime()) && jour.toISOString().slice(0, 10) === m[1] && !Number.isNaN(Date.parse(v))
}

// La date (UTC, AAAA-MM-JJ) d'un instant déjà validé.
export const jourUtc = (quand) => new Date(quand).toISOString().slice(0, 10)

// Une entrée : exactement les champs connus, chacun de la bonne forme. Rend la part montrée par le site.
export function validerEntree(brut, ou) {
  exiger(estObjet(brut), ou, 'un objet JSON est attendu')
  const inconnus = Object.keys(brut).filter((k) => !CHAMPS.includes(k) && k !== CHAMP_REGLE)
  exiger(inconnus.length === 0, ou, `champ inattendu « ${inconnus[0]} »`)
  const manquants = CHAMPS.filter((k) => !(k in brut))
  exiger(manquants.length === 0, ou, `champ manquant « ${manquants[0]} »`)
  const { quand, auteur, empreinte, parent, statut, version_charte: version } = brut
  exiger(STATUTS.includes(statut), ou, `« statut » doit valoir ${STATUTS.join(', ')}`)
  exiger(typeof empreinte === 'string' && MOTIF_EMPREINTE.test(empreinte), ou, '« empreinte » : 64 caractères hexadécimaux en minuscules')
  exiger(typeof parent === 'string' && MOTIF_EMPREINTE.test(parent), ou, '« parent » : 64 caractères hexadécimaux en minuscules')
  exiger(compteValide(auteur), ou, '« auteur » : un @compte GitHub, sans « @ »')
  exiger(quandValide(quand), ou, '« quand » : une date ISO 8601 réelle, avec fuseau horaire')
  exiger(typeof version === 'string' && MOTIF_VERSION.test(version), ou, '« version_charte » : un numéro de version (1, 1.2…)')
  const promue = statut === 'promue'
  const regleAttendue = `regles/${empreinte}.py`
  exiger(promue ? brut[CHAMP_REGLE] === regleAttendue : !(CHAMP_REGLE in brut), ou,
    promue ? `« regle » doit valoir « regles/<empreinte>.py »` : '« regle » n’appartient qu’à une règle promue')
  return { quand, auteur, empreinte, statut, versionCharte: version }
}

// Un journal `registre.jsonl` : une entrée par ligne, découpé sur « \n » seulement, comme le moteur. La
// dernière ligne finit par « \n » ; toute autre ligne vide est une erreur. Une empreinte n'est jugée
// (promue ou rejetée) qu'une fois ; une entrée écartée ne fait pas doublon.
export function lireJournal(texte, defi, fichier) {
  const lignes = texte.split('\n')
  if (lignes.at(-1) === '') lignes.pop()
  const juges = new Set()
  const entrees = lignes.map((ligne, i) => {
    const ou = `${fichier} ligne ${i + 1}`
    exiger(ligne.length <= LIMITES.caracteresParLigne, ou, `ligne trop longue (plus de ${LIMITES.caracteresParLigne} caractères)`)
    let brut
    try {
      brut = JSON.parse(ligne)
    } catch {
      throw new RegistreInvalide(ou, 'pas du JSON valide')
    }
    const entree = validerEntree(brut, ou)
    if (STATUTS_JUGES.includes(entree.statut)) {
      exiger(!juges.has(entree.empreinte), ou, 'empreinte déjà jugée plus haut')
      juges.add(entree.empreinte)
    }
    return entree
  })
  return { nom: defi, entrees }
}

// Tous les essais, chacun avec son défi : dans l'ordre des défis, puis du journal.
export function inscrits(registre) {
  if (!registre) return []
  return registre.defis.flatMap((d) => d.entrees.map((e) => ({ defi: d.nom, auteur: e.auteur, quand: e.quand, statut: e.statut })))
}

// --- concordance avec les données de la page des résultats ---------------------------------------------
// La page des résultats lit site/donnees.json, rassemblé depuis ce même registre par « python3 -m moteur
// page ». Les deux doivent dire la même chose : sinon l'instantané est périmé, et la construction échoue.

const cle = (v) => `${v.statut} ${v.empreinte} @${v.auteur}`
const memeListe = (a, b) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort())

function attendu(entrees) {
  const compteurs = Object.fromEntries(STATUTS.map((s) => [s, entrees.filter((e) => e.statut === s).length]))
  const verdicts = entrees.filter((e) => STATUTS_JUGES.includes(e.statut)).map(cle)
  const credits = {}
  for (const e of entrees.filter((x) => x.statut === 'promue')) credits[e.auteur] = (credits[e.auteur] ?? 0) + 1
  return { compteurs, verdicts, credits }
}

function ecartsDefi(nom, entrees, donnee) {
  if (!donnee) return [`défi « ${nom} » : au registre, absent des données des résultats`]
  const a = attendu(entrees)
  const ecarts = STATUTS.filter((s) => (donnee.compteurs?.[s] ?? 0) !== a.compteurs[s])
    .map((s) => `défi « ${nom} » : compteur « ${s} » : données ${donnee.compteurs?.[s] ?? 0}, registre ${a.compteurs[s]}`)
  if (!memeListe((donnee.verdicts ?? []).map(cle), a.verdicts)) ecarts.push(`défi « ${nom} » : les verdicts ne sont pas ceux du registre`)
  const credits = donnee.credits ?? {}
  if (!memeListe(Object.entries(credits).map(([k, n]) => `${k}:${n}`), Object.entries(a.credits).map(([k, n]) => `${k}:${n}`))) {
    ecarts.push(`défi « ${nom} » : les crédits ne sont pas ceux du registre`)
  }
  return ecarts
}

// Les écarts entre le registre et les défis des données (null : fichier absent). Vide si tout concorde.
export function ecartsAvecResultats(registre, defisDonnees) {
  const donnees = defisDonnees ?? []
  const auRegistre = registre.defis.filter((d) => d.entrees.length > 0)
  const ecarts = auRegistre.flatMap((d) => ecartsDefi(d.nom, d.entrees, donnees.find((x) => x.nom === d.nom)))
  const sansRegistre = donnees.filter((x) => !auRegistre.some((d) => d.nom === x.nom))
    .filter((x) => STATUTS.some((s) => (x.compteurs?.[s] ?? 0) > 0) || (x.verdicts ?? []).length > 0)
  return [...ecarts, ...sansRegistre.map((x) => `défi « ${x.nom} » : des essais dans les données, aucun au registre`)]
}
