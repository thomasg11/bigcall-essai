import type { NouvelleFil, PointActivite } from './calculs.mjs'
import type { Bilingue } from './valider.mjs'

interface VueTriable {
  projet: { slug: string; titre: Bilingue; participants: readonly unknown[] }
  activite: readonly PointActivite[] | null
}

export function listeProjets<V extends VueTriable>(
  vues: readonly V[],
  fil: readonly Pick<NouvelleFil, 'projet' | 'date'>[],
  locale: 'fr' | 'en',
  garder?: (vue: V) => boolean,
): V[]
