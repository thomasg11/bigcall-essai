import { fluxAtom, reponseAtom } from '@/lib/flux/flux'
import { LOCALES, isLocale } from '@/lib/i18n'
import { lireTableau } from '@/lib/projets/tableau'

// /flux/<langue>/<projet>/atom.xml : les nouvelles d'un seul projet.
export const dynamic = 'force-static'
export const dynamicParams = false

// Génération de bas en haut (les deux segments ici) : jamais de tableau vide.
export function generateStaticParams(): { lang: string; projet: string }[] {
  const slugs = lireTableau().projets.map((v) => v.projet.slug)
  if (slugs.length === 0) throw new Error('Flux : aucun projet dans projets/, les flux par projet seraient vides.')
  return LOCALES.flatMap((lang) => slugs.map((projet) => ({ lang, projet })))
}

export async function GET(_requete: Request, { params }: { params: Promise<{ lang: string; projet: string }> }): Promise<Response> {
  const { lang, projet } = await params
  if (!isLocale(lang)) return new Response('', { status: 404 })
  return reponseAtom(fluxAtom(lang, projet))
}
