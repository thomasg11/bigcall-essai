import { Fragment, type ReactNode } from 'react'

interface GabaritProps {
  texte: string
  valeurs: Readonly<Record<string, ReactNode>>
}

// Insère des éléments React dans une phrase traduite, à la place de ses {cles}.
// Les phrases restent entières dans les fichiers de textes ; rien n'est interprété comme HTML.
export function Gabarit({ texte, valeurs }: GabaritProps) {
  const morceaux = texte.split(/(\{\w+\})/g)
  return (
    <>
      {morceaux.map((morceau, i) => {
        const cle = /^\{(\w+)\}$/.exec(morceau)?.[1]
        return <Fragment key={i}>{cle !== undefined && cle in valeurs ? valeurs[cle] : morceau}</Fragment>
      })}
    </>
  )
}
