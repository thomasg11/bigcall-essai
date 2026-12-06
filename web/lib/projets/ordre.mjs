// L'ordre des projets, le même sur l'accueil et sur la page Projets : d'abord ceux qui ont le plus de
// personnes, puis l'activité des 30 derniers jours, puis la date de la dernière nouvelle, puis le nom.
// Aucun critère lié à un paiement ou à un soutien. Une seule fonction trie et filtre : la recherche et les
// filtres de la page Projets passeront par le paramètre `garder`.

const activite = (vue) => (vue.activite ?? []).reduce((s, p) => s + p.n, 0)

function derniereNouvelle(slug, fil) {
  return fil.reduce((max, n) => (n.projet === slug && n.date > max ? n.date : max), '')
}

/**
 * @param {readonly any[]} vues  les projets (vue.projet : slug, titre, participants ; vue.activite : points ou null)
 * @param {readonly any[]} fil   les nouvelles (projet, date)
 * @param {'fr' | 'en'} locale   langue du nom, pour le dernier départage
 * @param {(vue: any) => boolean} [garder]  filtre (tous par défaut)
 */
export function listeProjets(vues, fil, locale, garder = () => true) {
  const collator = new Intl.Collator(locale, { sensitivity: 'base', numeric: true })
  return vues
    .filter(garder)
    .map((vue) => ({ vue, personnes: vue.projet.participants.length, activite: activite(vue), date: derniereNouvelle(vue.projet.slug, fil) }))
    .sort(
      (a, b) =>
        b.personnes - a.personnes ||
        b.activite - a.activite ||
        b.date.localeCompare(a.date) ||
        collator.compare(a.vue.projet.titre[locale], b.vue.projet.titre[locale]),
    )
    .map(({ vue }) => vue)
}
