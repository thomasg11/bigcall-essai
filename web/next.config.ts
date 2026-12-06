import path from 'node:path'
import type { NextConfig } from 'next'
import { VARIABLE_CHEMIN_DE_BASE, VARIABLE_DEPOT, lireCheminDeBase, lireDepot } from './lib/construction.mjs'

// Sous-chemin d'hébergement (GitHub Pages : "/<dépôt>"). Vide par défaut. Une forme inattendue arrête la
// construction (voir README-construction.md).
const basePath = lireCheminDeBase(process.env[VARIABLE_CHEMIN_DE_BASE])

// L'adresse du dépôt public est lue par lib/depot.ts ; elle est validée ici aussi, pour échouer avant de
// construire la moindre page.
lireDepot(process.env[VARIABLE_DEPOT])

const nextConfig: NextConfig = {
  output: 'export',
  trailingSlash: true,
  basePath,
  env: {
    NEXT_PUBLIC_BASE_PATH: basePath,
  },
  poweredByHeader: false,
  // La racine du projet est web/ (npm y lance les scripts). Sans cela, Next la cherchait
  // au-dessus du dépôt, à cause d'un package-lock.json dans le dossier personnel.
  turbopack: {
    root: path.resolve(process.cwd()),
  },
  experimental: {
    globalNotFound: true,
  },
}

export default nextConfig
