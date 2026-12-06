import { SurCeProjet, participantsDe } from '@/components/moi/SurCeProjet'
import Link from 'next/link'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import type { NouvelleFil } from '@/lib/projets/calculs.mjs'
import type { ProjetVue } from '@/lib/projets/tableau'
import { projetPath } from '@/lib/routes'
import { Avancement } from './Avancement'
import { Activite } from './graphiques/Activite'
import { Arobase, Monogramme } from './Monogramme'
import { rejoindreId } from './Rejoindre'
import { titreNouvelle } from './tableau/Nouvelle'

interface ProjetCarteProps {
  vue: ProjetVue
  fil: readonly NouvelleFil[]
  projets: readonly ProjetVue[]
  locale: Locale
}

const pluriel = (f: { zero: string; un: string; plusieurs: string }, n: number): string =>
  fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

function Personnes({ vue, locale }: { vue: ProjetVue; locale: Locale }) {
  const c = getMessages(locale).carte
  const { participants } = vue.projet
  return (
    <div className="carte-personnes">
      <p className="carte-chiffre">{pluriel(c.personnes, participants.length)}</p>
      <ul className="carte-qui" role="list">
        {participants.map((x) => (
          <li key={x.compte}>
            <Monogramme compte={x.compte} taille={32} />
            <span>
              <Arobase compte={x.compte} locale={locale} />
              <span className="carte-role">{x.role[locale]}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

// La dernière décision du projet, ou à défaut sa dernière nouvelle (hors arrivées).
function Derniere({ vue, fil, projets, locale }: ProjetCarteProps) {
  const c = getMessages(locale).carte
  const siennes = fil.filter((n) => n.projet === vue.projet.slug && n.type !== 'arrivee')
  const decision = siennes.find((n) => n.type === 'decision')
  const n = decision ?? siennes[0]
  return (
    <div className="carte-derniere">
      <p className="carte-derniere-libelle">
        {decision ? c.derniereDecision : c.derniereNouvelle}
        {n ? <time dateTime={n.date}>{dateCourte(n.date, locale)}</time> : null}
      </p>
      <p className="carte-derniere-texte">{n ? titreNouvelle(n, projets, locale) : c.rien}</p>
    </div>
  )
}

// Une carte de projet sur l'accueil : où il en est, qui est dessus, son activité, sa dernière décision.
export function ProjetCarte({ vue, fil, projets, locale }: ProjetCarteProps) {
  const c = getMessages(locale).carte
  const { projet } = vue
  const titreId = `projet-${projet.slug}`
  return (
    <article className="carte" aria-labelledby={titreId} data-participants={participantsDe(projet)}>
      <header className="carte-tete">
        <h3 id={titreId}>{projet.titre[locale]}</h3>
        <p className="carte-resume">{projet.resume[locale]}</p>
      </header>
      <Avancement etapes={vue.etapes} projet={projet} locale={locale} id={`${titreId}-jauge`} />
      <div className="carte-releves">
        <Personnes vue={vue} locale={locale} />
        <Activite points={vue.activite} locale={locale} id={`${titreId}-activite`} />
      </div>
      <Derniere vue={vue} fil={fil} projets={projets} locale={locale} />
      <p className="carte-actions">
        <Link className="bouton bouton-plein" href={projetPath(locale, projet.slug)}>
          {fill(c.ouvrir, { projet: projet.titre[locale] })}
        </Link>
        <a id={`ouvrir-${rejoindreId(projet.slug)}`} className="bouton bouton-ligne si-pas-moi" href={`#${rejoindreId(projet.slug)}`} aria-haspopup="dialog">
          {c.rejoindre}
        </a>
        <SurCeProjet projet={projet} locale={locale} className="bouton bouton-ligne" />
      </p>
    </article>
  )
}
