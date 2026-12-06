// L'état réel du projet, pièce par pièce, pour la page « État ». Fonction pure : tout vient de l'appelant,
// qui le lit dans le dépôt (dossier moteur/, chartes, constante du dépôt public).
// Trois états, toujours écrits en mots à l'écran : fait, en cours, pas encore.

export const STATUTS_ETAT = ['fait', 'en_cours', 'pas_encore']

// Un défi : pas de charte = pas encore ; ouvert aux soumissions = fait ; sinon en cours, avec ce qui manque.
function etatDefi(p) {
  if (!p.charte) return { cle: 'defi', projet: p.slug, statut: 'pas_encore', manque: 'charte' }
  if (p.charte.ouvert) return { cle: 'defi', projet: p.slug, statut: 'fait', version: p.charte.version, manque: null }
  const manque = p.enSuspens ? 'suspens' : p.charte.signee ? 'ouverture' : 'signature'
  return { cle: 'defi', projet: p.slug, statut: 'en_cours', version: p.charte.version, manque }
}

// entree : { moteur: bool, depot: string | null, projets: [{ slug, charte: { version, signee, ouvert } | null, enSuspens: bool }] }
export function etatDuProjet(entree) {
  return [
    { cle: 'moteur', statut: entree.moteur ? 'fait' : 'pas_encore' },
    ...entree.projets.map(etatDefi),
    { cle: 'soumission', statut: entree.depot ? 'fait' : 'pas_encore' },
    // Qui décide : aujourd'hui le porteur seul ; l'approbation des chartes par les participants reste à venir.
    { cle: 'decisions', statut: 'en_cours' },
    { cle: 'vote', statut: 'pas_encore' },
    { cle: 'enquete', statut: 'pas_encore' },
  ]
}

// Le décompte affiché en tête de page (« 1 fait, 2 en cours, 3 pas encore »).
export function decompte(pieces) {
  return Object.fromEntries(STATUTS_ETAT.map((s) => [s, pieces.filter((p) => p.statut === s).length]))
}
