import { CopyButton } from '@/components/CopyButton'
import { CharteBloc } from '@/components/resultats/CharteBloc'
import { DefiResultats } from '@/components/resultats/DefiResultats'
import { consigneTexte } from '@/lib/defi-texte'
import { type Locale, getMessages } from '@/lib/i18n'
import type { ProjetVue } from '@/lib/projets/tableau'

interface ConcretProps {
  vue: ProjetVue
  locale: Locale
}

// Le détail technique, replié par défaut (<details>, sans JavaScript) : la charte complète, les verdicts
// et compteurs du registre, la consigne entière. Les ancres #charte et #agent restent valables : une ancre
// visée ouvre le repli (OuvrirAncre).
export function Concret({ vue, locale }: ConcretProps) {
  const m = getMessages(locale)
  const t = m.projetPage.detail
  const { charte, resultats } = vue
  if (!charte && !resultats) return null
  const texte = charte ? consigneTexte(charte, m) : null
  return (
    <section className="section pj-detail-section" aria-labelledby="detail-titre">
      <div className="wrap">
        <details className="pj-detail">
          <summary>
            <h2 id="detail-titre">{t.titre}</h2>
            <span className="pj-detail-texte">{t.texte}</span>
          </summary>
          <div id="charte" className="pj-detail-bloc">
            {resultats ? (
              <DefiResultats defi={resultats} m={m} locale={locale} titre={m.projet.verdictsTitre} />
            ) : charte ? (
              <>
                <h3>{t.charte}</h3>
                <CharteBloc charte={charte} m={m} />
                <p className="sans-verdict">{m.projet.sansVerdicts}</p>
              </>
            ) : null}
          </div>
          {charte && texte ? (
            <div id="agent" className="pj-detail-bloc">
              <h3>{t.consigne}</h3>
              <p className="etiquette-attente">{m.consigne.apercu}</p>
              <pre id={`consigne-complete-${charte.defi}`} className="consigne-texte">
                {texte}
              </pre>
              <CopyButton
                targetId={`consigne-complete-${charte.defi}`}
                text={texte}
                labels={{ copier: m.consigne.copier, copie: m.consigne.copie, repli: m.consigne.repli }}
              />
            </div>
          ) : null}
        </details>
      </div>
    </section>
  )
}
