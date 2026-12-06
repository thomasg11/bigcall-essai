import type { CSSProperties } from 'react'

interface CompteurProps {
  valeur: number
  libelle: string
  // Catégorie du compteur : sa couleur (jeton CSS --cat-<categorie>) ne vaut que pour le chiffre significatif.
  categorie: 'projets' | 'personnes' | 'decisions'
}

const CHIFFRES = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']

// Un compteur à tambours, comme sur un instrument : chaque chiffre est une bande 0-9 qu'on fait tourner
// jusqu'à sa valeur. Sans JavaScript ou avec « moins de mouvement », la valeur finale est affichée d'emblée.
export function Compteur({ valeur, libelle, categorie }: CompteurProps) {
  const chiffres = String(Math.max(0, Math.trunc(valeur))).padStart(2, '0').split('')
  return (
    <div className={`compteur compteur-${categorie}`} data-graphique="">
      <dt className="compteur-libelle">{libelle}</dt>
      <dd className="compteur-valeur">
        <span className="sr-only">{valeur}</span>
        <span className="tambours" aria-hidden="true">
          {chiffres.map((c, i) => (
            <span
              key={i}
              className={`tambour${i < chiffres.length - String(valeur).length ? ' tambour-zero' : ''}`}
              style={{ '--chiffre': Number(c), '--rang': i } as CSSProperties}
            >
              <span className="tambour-bande">
                {CHIFFRES.map((x) => (
                  <span key={x}>{x}</span>
                ))}
              </span>
            </span>
          ))}
        </span>
      </dd>
    </div>
  )
}
