import { type Locale, dateCourte, getMessages } from '@/lib/i18n'
import type { Soutien, VueSoutiens } from '@/lib/projets/soutiens.mjs'
import { trierSoutiens } from '@/lib/projets/soutiens.mjs'
import { NomSoutien } from './NomSoutien'

export function montantLisible(montant: number, devise: string, locale: Locale): string {
  const entier = Number.isInteger(montant)
  return new Intl.NumberFormat(locale, { style: 'currency', currency: devise, maximumFractionDigits: entier ? 0 : 2 }).format(montant)
}

interface VueProps {
  vue: VueSoutiens
  id: string
  defaut: boolean
  soutiens: readonly Soutien[]
  contributeurs: ReadonlySet<string>
  locale: Locale
}

// Une vue de la liste (« les derniers » ou « les plus grands »). Les deux sont dans la page ; l'ancre
// (:target) choisit laquelle se voit, sans JavaScript, comme le filtre des nouvelles.
export function VueSoutiensListe({ vue, id, defaut, soutiens, contributeurs, locale }: VueProps) {
  const t = getMessages(locale).soutiensPage
  return (
    <section id={id} className={defaut ? 'vue-filtre vue-defaut' : 'vue-filtre'} aria-labelledby={`${id}-titre`}>
      <h3 id={`${id}-titre`} className="vue-titre">
        {t.vues[vue]}
      </h3>
      {vue === 'grands' ? <p className="note soutiens-note">{t.grandsNote}</p> : null}
      <ol className="soutiens-liste" role="list">
        {trierSoutiens(soutiens, vue).map((s) => (
          <li key={s.rang} className="soutien-ligne">
            <NomSoutien s={s} contributeurs={contributeurs} locale={locale} />
            {s.message ? <q className="soutien-message">{s.message}</q> : <span />}
            <time dateTime={s.date} className="soutien-date">
              {dateCourte(s.date, locale)}
            </time>
            <span className="soutien-montant">{s.montantPublic && s.montant !== null && s.devise ? montantLisible(s.montant, s.devise, locale) : ''}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
