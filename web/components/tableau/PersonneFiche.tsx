import Link from 'next/link'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import { additionner, type Personne } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { projetPath } from '@/lib/routes'
import { Activite } from '../graphiques/Activite'
import { Arobase, Monogramme } from '../Monogramme'
import { Gabarit } from '../resultats/Gabarit'

interface PersonneFicheProps {
  p: Personne
  projets: readonly ProjetVue[]
  locale: Locale
  niveau?: 'h2' | 'h3'
  // Sur la page Personnes : l'activité de ses projets en plus.
  avecActivite?: boolean
}

const pluriel = (f: { zero: string; un: string; plusieurs: string }, n: number): string =>
  fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

// Une personne : son @compte, ce qu'elle fait sur chaque projet, ses décisions, ses essais inscrits au
// registre (s'il y en a). Pas de points, pas de rang.
export function PersonneFiche({ p, projets, locale, niveau = 'h3', avecActivite = false }: PersonneFicheProps) {
  const t = getMessages(locale).personnes
  const Titre = niveau
  const siens = p.projets.map((x) => ({ ...x, vue: projets.find((v) => v.projet.slug === x.slug) }))
  const activite = additionner(siens.map((x) => x.vue?.activite ?? null))
  return (
    <article className="personne">
      <Monogramme compte={p.compte} taille={48} />
      <div className="personne-corps">
        <Titre className="personne-nom">
          <Arobase compte={p.compte} locale={locale} />
        </Titre>
        {siens.length > 0 ? (
          <ul className="personne-roles" role="list">
            {siens.map((x) => (
              <li key={x.slug}>
                <Gabarit
                  texte={t.role}
                  valeurs={{
                    role: x.role[locale],
                    projet: x.vue ? <Link href={projetPath(locale, x.slug)}>{x.vue.projet.titre[locale]}</Link> : x.slug,
                  }}
                />
              </li>
            ))}
          </ul>
        ) : (
          <p className="personne-roles">{t.sansProjet}</p>
        )}
        <p className="personne-releve">
          <span className="personne-decisions">{pluriel(t.decisions, p.decisions)}</span>
          <span className="personne-decisions">{pluriel(t.regles, p.reglesAdmises)}</span>
          {p.essais > 0 ? <span className="personne-decisions">{pluriel(t.essais, p.essais)}</span> : null}
          <span>{fill(t.depuis, { date: dateCourte(p.arrivee, locale) })}</span>
        </p>
      </div>
      {avecActivite ? <Activite points={activite} locale={locale} id={`activite-${p.compte}`} titre={t.activite} /> : null}
    </article>
  )
}
