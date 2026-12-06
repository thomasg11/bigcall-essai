import type { Metadata } from 'next'
import { BASE_PATH, SITE_NAME, SITE_URL } from './site'

// Icônes et image de partage du kit du logo, servies depuis web/public/. Les chemins écrits à la main ne
// reçoivent pas le basePath de Next : on le préfixe ici (doc Next 16, basePath). Les icônes sont déclarées
// dans les deux mises en page racines, (racine) et [lang], avec la même valeur.
export const ICONES: NonNullable<Metadata['icons']> = {
  icon: [
    { url: `${BASE_PATH}/favicon.ico`, sizes: '48x48' },
    { url: `${BASE_PATH}/favicon.svg`, type: 'image/svg+xml' },
  ],
  apple: [{ url: `${BASE_PATH}/apple-touch-icon.png`, sizes: '180x180' }],
}

// L'image de partage (1200 × 630). Next la rend absolue avec metadataBase (SITE_URL), en joignant le chemin
// de SITE_URL : SITE_URL doit donc être une origine seule (https://exemple.org), comme pour les liens
// hreflang. Sans SITE_URL, on ne déclare pas d'image : Next écrirait sinon une adresse localhost.
export function imagePartage(accroche: string): Pick<Metadata, 'twitter'> & { images?: { url: string; width: number; height: number; alt: string }[] } {
  if (!SITE_URL) return { twitter: { card: 'summary' } }
  const image = { url: `${BASE_PATH}/og.png`, width: 1200, height: 630, alt: `${SITE_NAME}. ${accroche}` }
  return { images: [image], twitter: { card: 'summary_large_image', images: [image] } }
}
