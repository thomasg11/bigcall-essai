interface AuteurProps {
  nom: string
}

// L'auteur tel que le registre l'écrit. Quand la soumission passera par GitHub, c'est ici seulement
// qu'il deviendra un @compte (et peut-être un lien vers son profil).
export function Auteur({ nom }: AuteurProps) {
  return <span className="auteur">{nom}</span>
}
