import type { Locale } from '@/lib/i18n'
import { fill, getMessages } from '@/lib/i18n'
import type { Soutien } from '@/lib/projets/soutiens.mjs'
import { trierSoutiens } from '@/lib/projets/soutiens.mjs'
import { BASE_PATH } from '@/lib/site'

interface DefilantProps {
  soutiens: readonly Soutien[]
  locale: Locale
  // Où mène la case « Ton nom ici » (l'encart Soutenir de la page Soutiens).
  versSoutenir: string
  id: string
}

function Entree({ s, locale }: { s: Soutien; locale: Locale }) {
  const t = getMessages(locale).soutiensPage
  if (s.anonyme) return <span className="defilant-nom">{t.anonyme}</span>
  const nom = s.nom ?? `@${s.compte}`
  // Logo fourni par le soutien, fichier local déjà à la bonne taille : next/image n'optimise rien en export
  // statique sans chargeur, d'où une simple balise img.
  // eslint-disable-next-line @next/next/no-img-element
  if (s.logo) return <img className="defilant-logo" src={`${BASE_PATH}/soutiens/${s.logo}`} alt={nom} height={32} loading="lazy" decoding="async" />
  return <span className="defilant-nom">{nom}</span>
}

// Le bandeau des soutiens : les derniers en tête, puis la case « Ton nom ici ». Il défile lentement en
// boucle seulement si le mouvement est permis ; il s'arrête au survol et au focus. La boucle a besoin d'une
// seconde copie : elle est cachée aux lecteurs d'écran et sans lien. Sous mouvement réduit (et par défaut,
// dans le CSS), c'est une rangée immobile qu'on fait défiler soi-même. Vide : une phrase et la case.
export function Defilant({ soutiens, locale, versSoutenir, id }: DefilantProps) {
  const t = getMessages(locale).soutiensPage
  const liste = trierSoutiens(soutiens, 'derniers')
  const vide = liste.length === 0
  const entrees = (copie: boolean) => (
    <ul className={copie ? 'defilant-piste defilant-copie' : 'defilant-piste'} role="list" aria-hidden={copie || undefined}>
      {liste.map((s) => (
        <li key={s.rang}>
          <Entree s={s} locale={locale} />
        </li>
      ))}
      <li>
        {copie ? (
          <span className="defilant-case">{t.tonNom}</span>
        ) : (
          <a className="defilant-case" href={versSoutenir}>
            {t.tonNom}
          </a>
        )}
      </li>
    </ul>
  )
  return (
    <section className={vide ? 'defilant defilant-vide' : 'defilant'} aria-labelledby={`${id}-titre`}>
      <div className="wrap defilant-tete">
        <h2 id={`${id}-titre`} className="defilant-titre">
          {fill(t.bandeauTitre)}
        </h2>
        {vide ? (
          <p className="defilant-phrase">{t.bandeauVide}</p>
        ) : (
          // Un moyen d'arrêter le mouvement pour de bon (WCAG 2.2.2), sans JavaScript : une case à cocher lue par :has().
          <label className="defilant-arret">
            <input type="checkbox" />
            {t.arret}
          </label>
        )}
      </div>
      <div className="defilant-fenetre" tabIndex={vide ? undefined : 0} aria-labelledby={vide ? undefined : `${id}-titre`} role={vide ? undefined : 'region'}>
        <div className="defilant-rail">
          {entrees(false)}
          {vide ? null : entrees(true)}
        </div>
      </div>
    </section>
  )
}
