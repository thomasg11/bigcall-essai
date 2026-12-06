import type { ReactNode } from 'react'

interface PanneauProps {
  id: string
  // Ancre du bouton qui ouvre le panneau : la fermeture y ramène le focus.
  retour: string
  titre: string
  fermer: string
  fermerAide: string
  children: ReactNode
}

// Un panneau latéral ouvert par son ancre (#id) : il marche sans JavaScript, par :target.
// PanelKeys ajoute le focus dans le panneau, la page inerte derrière et Échap.
export function Panneau({ id, retour, titre, fermer, fermerAide, children }: PanneauProps) {
  return (
    <div id={id} className="panneau" data-panneau="" data-retour={retour}>
      <a className="panneau-fond" href={retour} tabIndex={-1} aria-hidden="true" />
      <section className="panneau-corps" role="dialog" aria-modal="false" aria-labelledby={`${id}-titre`} tabIndex={-1}>
        <div className="panneau-tete">
          <h2 id={`${id}-titre`}>{titre}</h2>
          <a className="bouton bouton-ligne bouton-petit" href={retour}>
            {fermer}
          </a>
        </div>
        {children}
        <p className="note">{fermerAide}</p>
      </section>
    </div>
  )
}
