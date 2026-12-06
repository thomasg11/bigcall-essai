import { Arobase, Monogramme } from '@/components/Monogramme'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'

interface EquipeProps {
  vue: ProjetVue
  fil: readonly NouvelleFil[]
  locale: Locale
}

const pluriel = (f: { zero: string; un: string; plusieurs: string }, n: number): string =>
  fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

// Qui est dessus et qui fait quoi : le rôle de chacun, sa date d'arrivée, les décisions prises sur ce projet.
export function Equipe({ vue, fil, locale }: EquipeProps) {
  const m = getMessages(locale)
  const { projet } = vue
  return (
    <section aria-labelledby="equipe-titre">
      <div>
        <h2 id="equipe-titre">{m.projet.quiTitre}</h2>
        <ul className="equipe" role="list">
          {projet.participants.map((x) => {
            const decisions = fil.filter((n) => n.projet === projet.slug && n.type === 'decision' && n.qui === x.compte).length
            return (
              <li key={x.compte} className="equipe-membre">
                <Monogramme compte={x.compte} taille={56} />
                <div>
                  <h3 className="personne-nom">
                    <Arobase compte={x.compte} locale={locale} />
                  </h3>
                  <p className="equipe-role">{x.role[locale]}</p>
                  <p className="personne-releve">
                    <span className="personne-decisions">{pluriel(m.projet.decisionsPrises, decisions)}</span>
                    <span>{fill(m.personnes.depuis, { date: dateCourte(x.arrivee, locale) })}</span>
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}
