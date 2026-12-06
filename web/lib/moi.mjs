// « C'est mon compte » : une reconnaissance LOCALE, mémorisée dans ce navigateur seulement. Ce n'est pas
// une connexion et cela ne donne aucun droit : on s'en sert pour remplacer « Rejoindre » par « Tu es sur
// ce projet ». Rien n'est envoyé. La valeur lue est revalidée (forme d'un @compte GitHub) avant usage et
// ne sert qu'à choisir, en CSS, quels éléments déjà rendus afficher : elle n'est jamais injectée en HTML.
// public/moi.js (lu avant la première peinture) applique la même règle ; un test vérifie qu'ils concordent.
import { compteValide } from './projets/valider.mjs'

export const CLE_MOI = 'bigcall:compte'

// La règle CSS pour un compte mémorisé, ou null si la valeur n'a pas la forme d'un @compte.
export function regleMoi(compte) {
  if (!compteValide(compte)) return null
  const dans = `[data-participants~="${compte}"]`
  return `${dans} .si-pas-moi{display:none!important}${dans} .si-moi[data-pour="${compte}"]{display:contents}`
}

// Le porteur se reconnaît à son rôle (« porteur du projet »), tel qu'écrit dans projet.json.
export const estPorteur = (role) => /^porteu(?:r|se)\b/i.test(role.fr)

// Les projets où ce compte est participant, avec son rôle. Vide pour un compte inconnu ou mal formé.
export function projetsDuCompte(compte, projets) {
  if (!compteValide(compte)) return []
  return projets.flatMap((p) => {
    const x = p.participants.find((q) => q.compte === compte)
    return x ? [{ slug: p.slug, role: x.role, porteur: estPorteur(x.role) }] : []
  })
}
