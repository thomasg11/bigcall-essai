import Link from 'next/link'
import { type Locale, dateCourte, fill, getMessages, texteDonnee } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { projetPath } from '@/lib/routes'
import { Arobase } from '../Monogramme'

interface NouvelleProps {
  n: NouvelleFil
  projets: readonly ProjetVue[]
  locale: Locale
  // Sur la page d'un projet, inutile de répéter le nom du projet.
  sansProjet?: boolean
  avecDetail?: boolean
  niveau?: 'h2' | 'h3'
}

// Le titre d'une nouvelle. Une arrivée s'écrit à partir des participants du projet.
export function titreNouvelle(n: NouvelleFil, projets: readonly ProjetVue[], locale: Locale): string {
  if (n.titre) return texteDonnee(n.titre[locale], locale)
  const v = projets.find((p) => p.projet.slug === n.projet)
  const participant = v?.projet.participants.find((x) => x.compte === n.qui)
  return fill(getMessages(locale).nouvelle.arrivee, {
    qui: `@${n.qui ?? ''}`,
    projet: v?.projet.titre[locale] ?? '',
    role: participant?.role[locale] ?? '',
  })
}

function Source({ n, projets, locale }: { n: NouvelleFil; projets: readonly ProjetVue[]; locale: Locale }) {
  const m = getMessages(locale)
  const v = projets.find((p) => p.projet.slug === n.projet)
  if (!v) return <span>{m.nouvelle.site}</span>
  return <Link href={projetPath(locale, v.projet.slug)}>{v.projet.titre[locale]}</Link>
}

// Une ligne du fil : le type, la date, le projet, puis la phrase et qui l'a décidé.
export function Nouvelle({ n, projets, locale, sansProjet = false, avecDetail = true, niveau = 'h3' }: NouvelleProps) {
  const m = getMessages(locale)
  const Titre = niveau
  return (
    <article className={`nouvelle nouvelle-${n.type}`}>
      <p className="nouvelle-meta">
        <span className="nouvelle-type">{m.types[n.type]}</span>
        <time dateTime={n.date}>{dateCourte(n.date, locale)}</time>
        {sansProjet ? null : <Source n={n} projets={projets} locale={locale} />}
      </p>
      <Titre className="nouvelle-titre">{titreNouvelle(n, projets, locale)}</Titre>
      {avecDetail && n.detail ? <p className="nouvelle-detail">{texteDonnee(n.detail[locale], locale)}</p> : null}
      {n.qui && n.type !== 'arrivee' ? (
        <p className="nouvelle-qui">
          {m.nouvelle.par} <Arobase compte={n.qui} locale={locale} />
        </p>
      ) : null}
    </article>
  )
}
