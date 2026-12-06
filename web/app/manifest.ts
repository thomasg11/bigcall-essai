import type { MetadataRoute } from 'next'
import { getMessages } from '@/lib/i18n'
import { BASE_PATH, SITE_NAME } from '@/lib/site'

// Le manifeste de l'application (doc Next 16, manifest.ts), à partir de kit/web/site.webmanifest. Généré
// plutôt que copié : un start_url « / » ignorerait le sous-chemin d'hébergement. Next ajoute lui-même le
// <link rel="manifest"> avec le basePath. En output « export », seule une réponse statique est permise.
export const dynamic = 'force-static'

type Icone = NonNullable<MetadataRoute.Manifest['icons']>[number]

const icone = (fichier: string, taille: string, purpose?: 'maskable'): Icone => ({
  src: `${BASE_PATH}/${fichier}`,
  sizes: taille,
  type: 'image/png',
  ...(purpose ? { purpose } : {}),
})

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: SITE_NAME,
    short_name: SITE_NAME,
    description: getMessages('en').accueil.accroche.join(' '),
    start_url: `${BASE_PATH}/`,
    scope: `${BASE_PATH}/`,
    display: 'standalone',
    background_color: '#0f1214',
    theme_color: '#0f1214',
    icons: [icone('icon-192.png', '192x192'), icone('icon-512.png', '512x512'), icone('icon-maskable-512.png', '512x512', 'maskable')],
  }
}
