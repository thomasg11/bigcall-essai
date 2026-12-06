// projets/soutiens.json : les personnes et structures qui soutiennent le site. Fonctions pures, testées.
// Forme : { "soutiens": [ { "date": "AAAA-MM-JJ", "nom"?: "…", "compte"?: "…", "message"?: "…",
//   "montant"?: 25, "devise"?: "EUR", "montant_public"?: true, "logo"?: "nom-du-fichier.svg", "anonyme"?: false } ] }
// Soutenir donne un signe de reconnaissance et une place sur la page Soutiens, rien d'autre : aucune
// fonction d'ordre (projets, contributeurs, admission, votes) ne lit ces données.
// Texte fourni par des tiers : longueurs bornées, caractères de contrôle et adresses refusés. React échappe
// le reste à l'affichage. Les logos sont des fichiers locaux (web/public/soutiens/), jamais une adresse.
import { ProjetInvalide, compteValide } from './valider.mjs'

const CLES = ['date', 'nom', 'compte', 'message', 'montant', 'devise', 'montant_public', 'logo', 'anonyme']
export const NOM_MAX = 60
export const MESSAGE_MAX = 140
const MONTANT_MAX = 1_000_000
const MOTIF_LOGO = /^[a-z0-9][a-z0-9-]{0,60}\.(svg|png)$/
const CONTROLE = /[\u0000-\u001f\u007f-\u009f\u2028\u2029]/
const ADRESSE = /:\/\/|^\/\/|www\./i

const estObjet = (v) => typeof v === 'object' && v !== null && !Array.isArray(v)

function vraieDate(v) {
  if (typeof v !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v)) return false
  const d = new Date(`${v}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === v
}

function texte(v, p, max) {
  if (typeof v !== 'string' || v.trim() === '') throw new ProjetInvalide(p, 'un texte non vide')
  if (v.length > max) throw new ProjetInvalide(p, `au plus ${max} caractères`)
  if (CONTROLE.test(v)) throw new ProjetInvalide(p, 'un texte sans retour à la ligne ni caractère de contrôle')
  if (ADRESSE.test(v)) throw new ProjetInvalide(p, 'un texte sans adresse web')
  return v.trim()
}

function montant(s, p) {
  if (s.montant === undefined) {
    const orphelin = ['devise', 'montant_public'].find((k) => k in s)
    if (orphelin) throw new ProjetInvalide(`${p}.${orphelin}`, 'rien sans « montant »')
    return {}
  }
  const m = s.montant
  if (typeof m !== 'number' || !Number.isFinite(m) || m <= 0 || m > MONTANT_MAX || Math.round(m * 100) !== m * 100) {
    throw new ProjetInvalide(`${p}.montant`, `un nombre positif d'au plus deux décimales, jusqu'à ${MONTANT_MAX}`)
  }
  if (typeof s.devise !== 'string' || !/^[A-Z]{3}$/.test(s.devise)) throw new ProjetInvalide(`${p}.devise`, 'un code de devise en trois lettres (EUR, USD…)')
  if (typeof s.montant_public !== 'boolean') throw new ProjetInvalide(`${p}.montant_public`, 'true ou false : le soutien accepte-t-il que le montant soit affiché ?')
  return { montant: m, devise: s.devise, montantPublic: s.montant_public }
}

function identite(s, p) {
  if (s.anonyme !== undefined && typeof s.anonyme !== 'boolean') throw new ProjetInvalide(`${p}.anonyme`, 'true ou false')
  if (s.anonyme) {
    const nomme = ['nom', 'compte', 'logo'].find((k) => k in s)
    if (nomme) throw new ProjetInvalide(`${p}.${nomme}`, 'rien pour un soutien anonyme')
    return { anonyme: true, nom: null, compte: null, logo: null }
  }
  if (!('nom' in s) && !('compte' in s)) throw new ProjetInvalide(`${p}.nom`, 'un nom ou un compte (ou « anonyme »: true)')
  const nom = 'nom' in s ? texte(s.nom, `${p}.nom`, NOM_MAX) : null
  if ('compte' in s && !compteValide(s.compte)) throw new ProjetInvalide(`${p}.compte`, 'un @compte GitHub valable, sans @')
  if ('logo' in s && (typeof s.logo !== 'string' || !MOTIF_LOGO.test(s.logo))) {
    throw new ProjetInvalide(`${p}.logo`, 'un nom de fichier local en .svg ou .png, posé dans web/public/soutiens/ (aucune adresse distante)')
  }
  return { anonyme: false, nom, compte: s.compte ?? null, logo: s.logo ?? null }
}

export function validerSoutiens(brut, fichier = 'projets/soutiens.json') {
  if (!estObjet(brut)) throw new ProjetInvalide(fichier, 'un objet { "soutiens": [...] }')
  const enTrop = Object.keys(brut).filter((k) => k !== 'soutiens')
  if (enTrop.length > 0) throw new ProjetInvalide(`${fichier}.${enTrop[0]}`, 'aucune autre clé que « soutiens »')
  if (!Array.isArray(brut.soutiens)) throw new ProjetInvalide(`${fichier}.soutiens`, 'une liste')
  return brut.soutiens.map((s, i) => {
    const p = `${fichier}.soutiens[${i}]`
    if (!estObjet(s)) throw new ProjetInvalide(p, 'un objet')
    const inconnue = Object.keys(s).find((k) => !CLES.includes(k))
    if (inconnue) throw new ProjetInvalide(`${p}.${inconnue}`, `seulement ${CLES.join(', ')}`)
    if (!vraieDate(s.date)) throw new ProjetInvalide(`${p}.date`, 'une date AAAA-MM-JJ réelle')
    const message = 'message' in s ? texte(s.message, `${p}.message`, MESSAGE_MAX) : null
    return { rang: i, date: s.date, message, ...identite(s, p), montant: null, devise: null, montantPublic: false, ...montant(s, p) }
  })
}

// Les @comptes qui portent la marque « Soutien » (jamais un soutien anonyme).
export function comptesSoutiens(soutiens) {
  return new Set(soutiens.filter((s) => !s.anonyme && s.compte).map((s) => s.compte))
}

const parDate = (a, b) => b.date.localeCompare(a.date) || a.rang - b.rang

// Deux vues de la page Soutiens. « Plus grands » ne classe que les montants que leur auteur a rendus
// publics : un montant privé ne doit pas se deviner par sa place. Les autres suivent, par date.
export function trierSoutiens(soutiens, vue) {
  if (vue === 'derniers') return [...soutiens].sort(parDate)
  if (vue !== 'grands') throw new Error(`trierSoutiens : vue inconnue « ${vue} »`)
  const montre = (s) => (s.montantPublic ? s.montant : null)
  return [...soutiens].sort((a, b) => {
    const ma = montre(a)
    const mb = montre(b)
    if (ma !== null && mb !== null) return mb - ma || parDate(a, b)
    if (ma !== null) return -1
    if (mb !== null) return 1
    return parDate(a, b)
  })
}
