import Link from 'next/link'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { estPorteur } from '@/lib/moi.mjs'
import type { Projet } from '@/lib/projets/valider.mjs'
import { personnePath } from '@/lib/routes'

// Les comptes d'un projet, pour l'attribut data-participants que lit la règle de public/moi.js.
export const participantsDe = (projet: Pick<Projet, 'participants'>): string => projet.participants.map((x) => x.compte).join(' ')

// « Tu es sur ce projet », une variante par participant, toutes cachées par défaut (.si-moi). Si ce
// navigateur a mémorisé l'un de ces comptes, la règle CSS montre la sienne et cache « Rejoindre »
// (.si-pas-moi). Sans JavaScript ou sans compte mémorisé, rien ne change.
export function SurCeProjet({ projet, locale, className }: { projet: Pick<Projet, 'participants'>; locale: Locale; className: string }) {
  const t = getMessages(locale).moi
  return projet.participants.map((x) => (
    <span key={x.compte} className="si-moi" data-pour={x.compte}>
      <Link className={className} href={personnePath(locale, x.compte)}>
        {estPorteur(x.role) ? t.porteur : fill(t.role, { role: x.role[locale] })}
      </Link>
    </span>
  ))
}
