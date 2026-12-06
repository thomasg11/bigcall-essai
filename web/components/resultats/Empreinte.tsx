interface EmpreinteProps {
  valeur: string
}

// Les douze premiers caractères d'une empreinte ; l'empreinte entière reste lisible au survol.
export function Empreinte({ valeur }: EmpreinteProps) {
  return (
    <code className="empreinte" title={valeur}>
      {valeur.slice(0, 12)}
    </code>
  )
}
