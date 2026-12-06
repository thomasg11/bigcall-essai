import { existsSync } from 'node:fs'
import path from 'node:path'
import { type Locale, dateCourte, fill, getMessages } from '@/lib/i18n'
import { decompte, etatDuProjet, type PieceEtat, type StatutEtat } from '@/lib/projets/etat.mjs'
import { lireTableau, type Tableau } from '@/lib/projets/tableau'
import { DEPOT_PUBLIC } from '@/lib/depot'

// État : l'état réel du projet, pièce par pièce, lu dans le dépôt à la construction. Trois états écrits en
// mots et marqués par une forme (plein, à moitié, vide) : la couleur ne porte jamais seule le sens.
const MOTEUR = path.join(process.cwd(), '..', 'moteur', '__init__.py')

function pieces(tableau: Tableau): PieceEtat[] {
  return etatDuProjet({
    moteur: existsSync(MOTEUR),
    depot: DEPOT_PUBLIC,
    projets: tableau.projets
      .filter((v) => v.projet.defi !== null)
      .map((v) => ({
        slug: v.projet.slug,
        enSuspens: v.projet.enSuspens !== null,
        charte: v.charte ? { version: v.charte.version, signee: v.charte.signeePar !== null, ouvert: v.charte.ouvert } : null,
      })),
  })
}

function Ligne({ piece, tableau, locale }: { piece: PieceEtat; tableau: Tableau; locale: Locale }) {
  const e = getMessages(locale).etatPage
  const statut = e.statuts[piece.statut]
  let titre: string, texte: string, source: string | null
  if (piece.cle === 'defi') {
    const vue = tableau.projets.find((v) => v.projet.slug === piece.projet)
    const projet = vue?.projet.titre[locale] ?? piece.projet
    const cle = piece.statut === 'fait' ? 'ouvert' : (piece.manque ?? 'charte')
    titre = fill(e.defi.titre, { projet })
    texte = fill(e.defi[cle], { version: piece.version ?? '', suspens: vue?.projet.enSuspens?.[locale] ?? '' })
    source = fill(e.defi.source, { defi: vue?.projet.defi ?? piece.projet })
  } else if (piece.cle === 'moteur' || piece.cle === 'soumission') {
    const t = e[piece.cle]
    titre = t.titre
    texte = piece.statut === 'fait' ? t.fait : t.pas_encore
    source = t.source
  } else if (piece.cle === 'decisions') {
    titre = e.decisions.titre
    texte = e.decisions.en_cours
    source = null
  } else {
    titre = e[piece.cle].titre
    texte = e[piece.cle].pas_encore
    source = null
  }
  return (
    <li className={`piece piece-${piece.statut}`}>
      <p className="piece-statut">
        <span className="piece-marque" aria-hidden="true" />
        {statut}
      </p>
      <div className="piece-corps">
        <h2 className="piece-titre">{titre}</h2>
        <p>{texte}</p>
        <p className="piece-source">{source ? fill(e.source, { source }) : e.sansSource}</p>
      </div>
    </li>
  )
}

export function PageEtat({ locale }: { locale: Locale }) {
  const e = getMessages(locale).etatPage
  const tableau = lireTableau()
  const liste = pieces(tableau)
  const n: Record<StatutEtat, number> = decompte(liste)
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <header className="page-tete">
        <div className="wrap">
          <h1>{e.titre}</h1>
          <p className="intro">{e.intro}</p>
          <p className="etat-decompte">{fill(e.decompte, { fait: String(n.fait), en_cours: String(n.en_cours), pas_encore: String(n.pas_encore) })}</p>
          <p className="note">
            <time dateTime={tableau.releve}>{fill(e.releve, { date: dateCourte(tableau.releve, locale) })}</time>
          </p>
        </div>
      </header>
      <div className="wrap page-corps">
        <ul className="pieces" role="list">
          {liste.map((p) => (
            <Ligne key={p.cle === 'defi' ? `defi-${p.projet}` : p.cle} piece={p} tableau={tableau} locale={locale} />
          ))}
        </ul>
      </div>
    </main>
  )
}
