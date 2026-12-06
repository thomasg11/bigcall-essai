import { CopyButton } from '@/components/CopyButton'
import { consigneTexte, titreDefi } from '@/lib/defi-texte'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'
import { ancre, projetPath } from '@/lib/routes'
import { DEPOT_PUBLIC } from '@/lib/depot'

// Connecter ton agent. La ligne à copier n'existe que si le dépôt public est connu (DEPOT_PUBLIC) ; sinon la
// page le dit, et montre ce qu'on peut déjà faire : lire la charte, préparer son agent avec la consigne.
function Ligne({ locale }: { locale: Locale }) {
  const a = getMessages(locale).agentPage
  if (!DEPOT_PUBLIC) return <p className="etiquette-attente agent-attente">{a.ligneAttente}</p>
  const ligne = fill(a.ligne, { depot: DEPOT_PUBLIC })
  return (
    <>
      <p className="note">{a.ligneTexte}</p>
      <pre id="ligne-agent" className="consigne-texte">
        {ligne}
      </pre>
      <CopyButton targetId="ligne-agent" text={ligne} labels={{ copier: a.copier, copie: a.copie, repli: getMessages(locale).consigne.repli }} />
    </>
  )
}

export function PageAgent({ locale }: { locale: Locale }) {
  const m = getMessages(locale)
  const a = m.agentPage
  const c = m.consigne
  const { projets } = lireTableau()
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{a.titre}</h1>
          <p className="intro">{a.intro}</p>
        </div>
      </header>
      <div className="wrap page-corps agent-page">
        <section aria-labelledby="ligne-titre" className="agent-bloc">
          <h2 id="ligne-titre">{a.ligneTitre}</h2>
          <Ligne locale={locale} />
        </section>
        <section aria-labelledby="deja-titre" className="agent-bloc">
          <h2 id="deja-titre">{a.dejaTitre}</h2>
          <p className="note">{a.dejaTexte}</p>
          {projets.map(({ projet, charte }) => {
            const titre = projet.titre[locale]
            if (!charte) return <p key={projet.slug}>{fill(a.sansCharte, { projet: titre })}</p>
            const id = `consigne-${projet.slug}-texte`
            const texte = consigneTexte(charte, m)
            return (
              <article key={projet.slug} className="agent-consigne" aria-labelledby={`${id}-titre`}>
                <h3 id={`${id}-titre`}>{fill(c.titre, { titre: titreDefi(charte, m) })}</h3>
                <p className="etiquette-attente">{c.apercu}</p>
                <pre id={id} className="consigne-texte">
                  {texte}
                </pre>
                <div className="copie">
                  <CopyButton targetId={id} text={texte} labels={{ copier: c.copier, copie: c.copie, repli: c.repli }} />
                  <a href={ancre(projetPath(locale, projet.slug), 'charte')}>{fill(a.lireCharte, { projet: titre })}</a>
                </div>
              </article>
            )
          })}
        </section>
      </div>
    </main>
  )
}
