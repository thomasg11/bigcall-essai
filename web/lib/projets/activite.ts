import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { compterParJour, fenetre, type PointActivite } from './calculs.mjs'

// L'activité d'un projet : les commits par jour qui touchent ses dossiers, lus dans l'historique git à la
// construction. Lecture seule, arguments fixes, sans shell. Si git est absent ou que le dossier n'est pas un
// dépôt, on rend null : la page dit « activité indisponible » plutôt que d'afficher des zéros.

const RACINE = path.join(process.cwd(), '..')
export const JOURS_ACTIVITE = 30

export function activite(chemins: readonly string[], fin: string): PointActivite[] | null {
  const debut = fenetre(fin, JOURS_ACTIVITE)[0]
  try {
    const sortie = execFileSync(
      'git',
      ['log', `--since=${debut}T00:00:00`, '--date=short', '--format=%ad', '--', ...chemins],
      { cwd: RACINE, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 15_000 },
    )
    return compterParJour(sortie.split('\n').filter(Boolean), fin, JOURS_ACTIVITE)
  } catch {
    return null
  }
}
