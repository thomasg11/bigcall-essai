import Link from 'next/link'
import { etapeEnCours } from '@/components/Avancement'
import { Monogramme } from '@/components/Monogramme'
import { Nouvelle } from '@/components/tableau/Nouvelle'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import { lienProfil } from '@/lib/construction.mjs'
import { memeCompte } from '@/lib/projets/calculs.mjs'
import { faitsPersonne } from '@/lib/projets/page.mjs'
import { comptesSoutiens } from '@/lib/projets/soutiens.mjs'
import { MarqueSoutien } from '@/components/soutiens/MarqueSoutien'
import type { Tableau } from '@/lib/projets/tableau'
import { projetPath, sectionPath } from '@/lib/routes'
import { DEPOT_PUBLIC } from '@/lib/depot'
import { BoutonMoi } from '@/components/moi/BoutonMoi'
import { Releve } from './personne/Releve'

type Formes = { un: string; plusieurs: string }
// En français, 0 prend le singulier (« 0 règle admise ») ; en anglais, le pluriel.
const forme = (f: Formes, n: number, locale: Locale): string => (n === 1 || (n === 0 && locale === 'fr') ? f.un : f.plusieurs)
type Pluriel = { zero: string; un: string; plusieurs: string }
const pluriel = (f: Pluriel, n: number): string => fill(n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs, { n: String(n) })

// La page d'une personne : son @compte public et ce qui s'est passé sur le site, rien d'autre. Pas de
// nom réel, pas d'avatar distant, pas de points ni de comparaison avec d'autres personnes.
export function PagePersonne({ compte, tableau, locale }: { compte: string; tableau: Tableau; locale: Locale }) {
  const m = getMessages(locale)
  const t = m.personnePage
  const f = faitsPersonne(compte, {
    projets: tableau.projets.map((v) => v.projet),
    fil: tableau.fil,
    admis: tableau.admis,
    releve: tableau.releve,
    inscrits: tableau.inscrits,
  })
  // Les essais n'apparaissent que s'il y en a : sans registre, la page reste celle d'avant.
  const reperes = [
    { n: f.projets.length, libelle: forme(t.projetsLabel, f.projets.length, locale) },
    { n: f.decisions.length, libelle: forme(t.decisionsLabel, f.decisions.length, locale) },
    { n: f.reglesAdmises, libelle: forme(t.reglesLabel, f.reglesAdmises, locale) },
    ...(f.essais > 0 ? [{ n: f.essais, libelle: forme(t.essaisLabel, f.essais, locale) }] : []),
  ]
  const regles = f.essais > 0 && f.reglesAdmises === 0 ? t.reglesAucuneAvecEssais : pluriel(t.regles, f.reglesAdmises)
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="pj-tete">
        <div className="wrap ps-tete">
          <nav aria-label={m.projet.filAriane} className="ariane">
            <ol role="list">
              <li>
                <Link href={sectionPath(locale, 'personnes')}>{m.menu.contributeurs.titre}</Link>
              </li>
              <li aria-current="page">@{compte}</li>
            </ol>
          </nav>
          <div className="ps-identite">
            <Monogramme compte={compte} taille={112} />
            <div>
              <h1 className="ps-compte">@{compte}</h1>
              {comptesSoutiens(tableau.soutiens).has(compte) ? <MarqueSoutien locale={locale} /> : null}
              <p className="ps-depuis">{fill(t.depuis, { date: dateCourte(f.arrivee, locale) })}</p>
              {DEPOT_PUBLIC ? (
                <p>
                  <a href={lienProfil(compte)} rel="noopener">
                    {t.profil}
                  </a>
                </p>
              ) : null}
              <BoutonMoi compte={compte} cestMoi={m.moi.cestMoi} plusMoi={m.moi.plusMoi} note={m.moi.note} />
            </div>
          </div>
        </div>
        <div className="wrap">
          <dl className="pj-reperes" aria-label={t.reperesTitre}>
            {reperes.map((r) => (
              <div key={r.libelle}>
                <dt className="sr-only">{r.libelle}</dt>
                <dd>
                  <span className="pj-repere-fort ps-chiffre">{r.n}</span>
                  <span>{r.libelle}</span>
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </header>
      <section className="section" aria-labelledby="ps-projets">
        <div className="wrap">
          <h2 id="ps-projets">{t.projetsTitre}</h2>
          {f.projets.length === 0 ? (
            <p className="note">{t.aucunProjet}</p>
          ) : (
          <ul className="ps-projets" role="list">
            {f.projets.map((p) => {
              const vue = tableau.projets.find((v) => v.projet.slug === p.slug)
              if (!vue) return null
              const arrivee = vue.projet.participants.find((x) => memeCompte(x.compte, compte))?.arrivee ?? f.arrivee
              return (
                <li key={p.slug} className="ps-projet">
                  <Link href={projetPath(locale, p.slug)} className="ps-projet-nom">
                    {vue.projet.titre[locale]}
                  </Link>
                  <span className="ps-projet-etape">{etapeEnCours(vue.etapes, vue.projet, locale) ?? m.etapes.terminees}</span>
                  <span>{fill(t.role, { role: p.role[locale] })}</span>
                  <span className="ps-projet-depuis">{fill(t.arrivees, { projet: vue.projet.titre[locale], date: dateCourte(arrivee, locale) })}</span>
                </li>
              )
            })}
          </ul>
          )}
        </div>
      </section>
      <section className="section" aria-labelledby="ps-faits">
        <div className="wrap ps-faits">
          <div>
            <h2 id="ps-faits">{t.faitsTitre}</h2>
            <Releve points={f.releve} locale={locale} id="releve-personne" />
            <p className="ps-regles">{regles}</p>
          </div>
          <div>
            <h3 className="ps-decisions-titre">{t.decisionsTitre}</h3>
            {f.decisions.length ? (
              <ol className="fil fil-complet" role="list">
                {f.decisions.map((n, i) => (
                  <li key={`${n.date}-${n.ordre}-${i}`}>
                    <Nouvelle n={n} projets={tableau.projets} locale={locale} />
                  </li>
                ))}
              </ol>
            ) : (
              <p className="note">{t.aucuneDecision}</p>
            )}
          </div>
        </div>
      </section>
    </main>
  )
}
