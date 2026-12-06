// Flux Atom 1.0 (RFC 4287), construits à la construction du site. Fonctions pures.
// Tout texte passe par echapperXml : aucune valeur n'est concaténée sans échappement.
import { createHash } from 'node:crypto'

// Caractères interdits en XML 1.0 (contrôles hors tabulation, saut de ligne, retour chariot).
const INTERDITS = /[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g

export function echapperXml(valeur) {
  return String(valeur)
    .replace(INTERDITS, '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;')
}

// Identifiant stable et valide sans nom de domaine : urn:uuid dérivé (SHA-1, forme de l'UUID v5) d'une clé.
// La même clé donne toujours le même identifiant, d'une construction à l'autre.
export function idStable(cle) {
  const h = createHash('sha1').update(String(cle)).digest('hex')
  const variante = ((parseInt(h[16], 16) & 0x3) | 0x8).toString(16)
  return `urn:uuid:${h.slice(0, 8)}-${h.slice(8, 12)}-5${h.slice(13, 16)}-${variante}${h.slice(17, 20)}-${h.slice(20, 32)}`
}

// Date AAAA-MM-JJ → horodatage RFC 3339 (minuit UTC). Refuse ce qui n'est pas une vraie date.
export function horodatage(jour) {
  const d = new Date(`${jour}T00:00:00Z`)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(jour)) || Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== jour) {
    throw new Error(`Flux : date invalide « ${jour} »`)
  }
  return `${jour}T00:00:00Z`
}

const element = (nom, texte, attributs = '') => `<${nom}${attributs}>${echapperXml(texte)}</${nom}>`
const lien = (href, rel) => `<link rel="${rel}" href="${echapperXml(href)}"/>`
const auteur = (nom) => `<author>${element('name', nom)}</author>`

function entree(e) {
  return [
    '  <entry>',
    `    ${element('id', e.id)}`,
    `    ${element('title', e.titre, ' type="text"')}`,
    `    ${element('updated', horodatage(e.jour))}`,
    `    ${lien(e.lien, 'alternate')}`,
    e.auteur ? `    ${auteur(e.auteur)}` : null,
    e.resume ? `    ${element('summary', e.resume, ' type="text"')}` : null,
    '  </entry>',
  ].filter((l) => l !== null).join('\n')
}

// flux : { id, langue, titre, sousTitre, lien, lienSelf, auteur, jourParDefaut, entrees: [{ id, titre, resume, lien, jour, auteur }] }
// updated du flux = la plus récente des entrées (stable : ne change pas si rien de neuf n'est publié) ;
// un flux sans entrée, encore valide, prend jourParDefaut (le jour du relevé).
export function construireAtom(flux) {
  const plusRecent = flux.entrees.length > 0 ? flux.entrees.map((e) => horodatage(e.jour)).sort().at(-1) : horodatage(flux.jourParDefaut)
  return [
    '<?xml version="1.0" encoding="utf-8"?>',
    `<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="${echapperXml(flux.langue)}">`,
    `  ${element('id', flux.id)}`,
    `  ${element('title', flux.titre, ' type="text"')}`,
    `  ${element('subtitle', flux.sousTitre, ' type="text"')}`,
    `  ${element('updated', plusRecent)}`,
    `  ${lien(flux.lien, 'alternate')}`,
    `  ${lien(flux.lienSelf, 'self')}`,
    `  ${auteur(flux.auteur)}`,
    ...flux.entrees.map(entree),
    '</feed>',
    '',
  ].join('\n')
}
