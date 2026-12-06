import type { ReactNode } from 'react'
import { type Locale, getMessages } from '@/lib/i18n'
import { SchemaEau2 } from './SchemaEau2'
import { SchemaEnergie } from './SchemaEnergie'

// Le schéma du problème d'un projet, choisi par son slug. Un projet sans schéma n'en montre pas : la page
// garde sa composition (le premier écran passe sur une colonne).
export function aUnSchema(slug: string): boolean {
  return slug === 'energie' || slug === 'eau-2'
}

export function Schema({ slug, locale }: { slug: string; locale: Locale }) {
  const s = getMessages(locale).schemas
  const id = `schema-${slug}`
  let dessin: ReactNode = null
  let textes: { desc: string; manque: string } | null = null
  if (slug === 'energie') {
    dessin = <SchemaEnergie t={s.energie} id={id} />
    textes = s.energie
  } else if (slug === 'eau-2') {
    dessin = <SchemaEau2 t={s['eau-2']} id={id} />
    textes = s['eau-2']
  }
  if (!dessin || !textes) return null
  return (
    <figure className="schema-figure">
      {dessin}
      <figcaption className="schema-legende">
        <span className="schema-cle">
          <span className="schema-pastille" aria-hidden="true" />
          {textes.manque}
        </span>
        <details className="schema-texte">
          <summary>{s.legende}</summary>
          <p>{textes.desc}</p>
        </details>
      </figcaption>
    </figure>
  )
}
