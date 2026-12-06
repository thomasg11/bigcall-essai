import { type Locale, getMessages } from '@/lib/i18n'

interface PrincipeProps {
  locale: Locale
}

// Comment ça marche : le fonctionnement en quatre temps (titre de la page). Les temps sont numérotés parce
// que l'ordre compte ; ceux qui n'existent pas encore sont marqués. L'énoncé du principe est sur « Ce que c'est ».
export function Principe({ locale }: PrincipeProps) {
  const p = getMessages(locale).principe
  return (
    <>
      <header className="page-tete">
        <div className="wrap">
          <h1>{p.fonctionnementTitre}</h1>
          <p className="intro">{p.intro}</p>
        </div>
      </header>
      <section className="section" aria-labelledby="fonctionnement-titre">
        <div className="wrap">
          <h2 id="fonctionnement-titre" className="sr-only">
            {p.fonctionnementTitre}
          </h2>
          <ol className="temps" role="list" aria-labelledby="fonctionnement-titre">
            {p.etapes.map((etape) => (
              <li key={etape.titre} className={etape.pret ? 'temps-un' : 'temps-un temps-attente'}>
                <h3>{etape.titre}</h3>
                <p>{etape.texte}</p>
                {etape.pret ? null : <p className="etiquette-attente">{p.pasEncore}</p>}
              </li>
            ))}
          </ol>
        </div>
      </section>
    </>
  )
}
