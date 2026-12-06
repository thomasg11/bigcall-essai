import type { GenreSocial } from '@/lib/site'

export type GenreIcone = GenreSocial | 'atom'

// Pictogrammes tracés à la main, au trait comme les graduations des cadrans : aucun logo officiel copié.
// Décoratifs (aria-hidden) : le lien qui les porte a son propre nom accessible.
const TRACES: Record<GenreIcone, readonly string[]> = {
  atom: ['M5 19a1 1 0 1 0 0-.01', 'M4 11a9 9 0 0 1 9 9', 'M4 4a16 16 0 0 1 16 16'],
  github: ['M7 5v10', 'M7 15a3 3 0 1 0 0 .01', 'M17 6a3 3 0 1 0 0 .01', 'M17 9c0 5-10 3-10 6'],
  x: ['M5 5l14 14', 'M19 5L5 19'],
  discord: ['M4 6h16v10H10l-4 3v-3H4z', 'M9 11h.01', 'M15 11h.01'],
  bluesky: ['M12 11C9 6 5 4 5 7c0 3 2 5 5 5-3 1-3 4 0 5 2 .5 2-3 2-6', 'M12 11c3-5 7-7 7-4 0 3-2 5-5 5 3 1 3 4 0 5-2 .5-2-3-2-6'],
  mastodon: ['M6 5h12v10a3 3 0 0 1-3 3h-4a4 4 0 0 1-4-4z', 'M9 13V9l3 2 3-2v4'],
}

export function Icone({ genre }: { genre: GenreIcone }) {
  return (
    <svg className="icone" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      {TRACES[genre].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  )
}
