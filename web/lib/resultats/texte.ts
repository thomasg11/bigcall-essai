import type { Locale, Messages } from '@/lib/i18n'

// Petits rendus de texte pour la page des résultats. Tout reste du texte : rien n'est interprété comme HTML.

type Libelles = Readonly<Record<string, string>>

export const ZONE_GLOBALE = '*'

// Identifiant brut (mesure, zone, scénario) rendu lisible : les soulignés deviennent des espaces.
export function brut(valeur: string): string {
  return valeur.replaceAll('_', ' ')
}

// Libellé d'une mesure dans la langue de la page, avec repli sur le nom brut.
export function mesure(nom: string, m: Messages): string {
  return (m.defis.mesures as Libelles)[nom] ?? brut(nom)
}

// Un nom écrit dans la charte (garde-fou, priorité) : traduit s'il est connu, sinon tel quel.
export function nomCharte(nom: string, m: Messages): string {
  return (m.results.nomsCharte as Libelles)[nom] ?? nom
}

export function zone(nom: string, m: Messages): string {
  return nom === ZONE_GLOBALE ? m.results.lieux.toutes : brut(nom)
}

// Lieu d'un garde-fou cédé : « * » y désigne le total des zones (garde-fou de portée total).
export function lieuCede(nom: string, m: Messages): string {
  return nom === ZONE_GLOBALE ? m.results.lieux.total : zone(nom, m)
}

export function motif(nom: string, m: Messages): string {
  return (m.results.motifs as Libelles)[nom] ?? brut(nom)
}

// Raison d'un rejet : les trois raisons constantes du moteur sont traduites ; une autre (message de la
// règle, à l'étage public) reste exactement telle quelle.
export function raison(texte: string, m: Messages): string {
  return (m.results.motifs as Libelles)[texte] ?? texte
}

export function signe(n: number): string {
  return n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '0'
}

export function nombre(n: number | null, m: Messages): string {
  return n === null ? m.results.bilan.manque : String(n)
}

// Date du verdict, en temps universel : la page est construite une fois, pour tous les fuseaux.
export function dateLisible(iso: string, locale: Locale, m: Messages): string {
  const instant = new Date(iso)
  if (Number.isNaN(instant.getTime())) return iso
  const format = new Intl.DateTimeFormat(locale === 'fr' ? 'fr-FR' : 'en-GB', {
    dateStyle: 'long',
    timeStyle: 'short',
    timeZone: 'UTC',
  })
  return `${format.format(instant)} (${m.results.fuseau})`
}
