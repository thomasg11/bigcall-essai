import { SITE_NAME } from '@/lib/site'
import { MARQUE_GESTE, MARQUE_STRUCTURE, MARQUE_VIEWBOX } from './marque-traces'

interface MarqueProps {
  className?: string
  // Sans nom : décorative (le lien qui l'entoure porte déjà le nom). Avec nom : une image « Big Call ».
  nommee?: boolean
}

// Le logotype dessiné : la structure (le mot, les têtes) suit la couleur du texte, le geste (soulignement,
// bras, main) prend le jaune du site. Un seul nom accessible là où il apparaît.
export function MarqueBigCall({ className, nommee = false }: MarqueProps) {
  return (
    <svg
      className={className ? `logotype ${className}` : 'logotype'}
      viewBox={MARQUE_VIEWBOX}
      {...(nommee ? { role: 'img', 'aria-label': SITE_NAME } : { 'aria-hidden': true })}
      focusable="false"
    >
      <path fill="currentColor" d={MARQUE_STRUCTURE} />
      <path className="logotype-geste" d={MARQUE_GESTE} />
    </svg>
  )
}
