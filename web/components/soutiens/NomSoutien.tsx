import Link from 'next/link'
import type { Locale } from '@/lib/i18n'
import { getMessages } from '@/lib/i18n'
import type { Soutien } from '@/lib/projets/soutiens.mjs'
import { personnePath } from '@/lib/routes'

// Le nom d'un soutien tel qu'il veut paraître : anonyme, son nom, ou son @compte. Le @compte devient un
// lien seulement si la personne contribue (sinon sa page n'existe pas).
export function NomSoutien({ s, contributeurs, locale, lien = true }: { s: Soutien; contributeurs: ReadonlySet<string>; locale: Locale; lien?: boolean }) {
  const t = getMessages(locale).soutiensPage
  if (s.anonyme) return <span className="soutien-nom soutien-anonyme">{t.anonyme}</span>
  const compte = s.compte ? `@${s.compte}` : null
  const versPage = lien && s.compte && contributeurs.has(s.compte) ? personnePath(locale, s.compte) : null
  const affiche = s.nom ?? compte
  return (
    <span className="soutien-nom">
      {versPage ? <Link href={versPage}>{affiche}</Link> : affiche}
      {s.nom && compte ? <span className="soutien-compte"> {compte}</span> : null}
    </span>
  )
}
