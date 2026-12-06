import type { Charte } from '@/lib/chartes'
import { consigneTexte, titreDefi } from '@/lib/defi-texte'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { CopyButton } from './CopyButton'
import { Panneau } from './Panneau'

interface ConsignePanelProps {
  locale: Locale
  charte: Charte
}

export const consigneId = (defi: string): string => `consigne-${defi}`

// La consigne d'un défi, dans un panneau ouvert par l'ancre #consigne-<défi>.
export function ConsignePanel({ locale, charte }: ConsignePanelProps) {
  const m = getMessages(locale)
  const c = m.consigne
  const id = consigneId(charte.defi)
  const texteId = `${id}-texte`
  const texte = consigneTexte(charte, m)
  return (
    <Panneau
      id={id}
      retour={`#ouvrir-${id}`}
      titre={fill(c.titre, { titre: titreDefi(charte, m) })}
      fermer={c.fermer}
      fermerAide={c.fermerAide}
    >
      <p className="etiquette-attente">{c.apercu}</p>
      <p className="panneau-texte">{c.explication}</p>
      <pre id={texteId} className="consigne-texte">
        {texte}
      </pre>
      <CopyButton targetId={texteId} text={texte} labels={{ copier: c.copier, copie: c.copie, repli: c.repli }} />
    </Panneau>
  )
}
