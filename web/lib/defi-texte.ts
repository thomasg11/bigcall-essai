import type { Charte, GardeFou } from './chartes'
import { fill, type Messages } from './i18n'

type Labels = Readonly<Record<string, string>>

// Une mesure inconnue des textes s'affiche telle que la charte l'écrit.
function label(labels: Labels, key: string): string {
  return labels[key] ?? key.replaceAll('_', ' ')
}

// Le titre vient de la charte ; une langue peut le traduire (messages : defis.titres).
export function titreDefi(charte: Charte, m: Messages): string {
  return (m.defis.titres as Labels)[charte.defi] ?? charte.titre
}

export function objectifTexte(charte: Charte, m: Messages): string {
  const { mesure, sens, agregat } = charte.objectif
  return fill(m.defis.objectif, {
    sens: label(m.defis.sens, sens),
    mesure: label(m.defis.mesures, mesure),
    agregat: label(m.defis.agregats, agregat),
  })
}

export function gardeFouTexte(garde: GardeFou, m: Messages): string {
  return fill(m.defis.gardeFou, {
    mesure: label(m.defis.mesures, garde.mesure),
    portee: label(m.defis.portees, garde.portee),
  })
}

// La consigne qu'on recopie pour son agent. Du texte brut, jamais du HTML.
export function consigneTexte(charte: Charte, m: Messages): string {
  const gardes = charte.gardeFous.map((g) => `- ${gardeFouTexte(g, m)}`).join('\n')
  return m.consigne.modele
    .map((ligne) =>
      fill(ligne, {
        titre: titreDefi(charte, m),
        defi: charte.defi,
        objectif: objectifTexte(charte, m),
        gardes,
      }),
    )
    .join('\n')
}
