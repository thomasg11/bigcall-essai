import { fluxAtom, reponseAtom } from '@/lib/flux/flux'
import { LOCALES, isLocale } from '@/lib/i18n'

// /flux/fr/atom.xml et /flux/en/atom.xml : tout le fil du site, écrit en fichier à la construction.
// Doc Next 16 : en output « export », seuls les GET statiques (dynamic = 'force-static') sont permis.
export const dynamic = 'force-static'
export const dynamicParams = false

export function generateStaticParams(): { lang: string }[] {
  return LOCALES.map((lang) => ({ lang }))
}

export async function GET(_requete: Request, { params }: { params: Promise<{ lang: string }> }): Promise<Response> {
  const { lang } = await params
  if (!isLocale(lang)) return new Response('', { status: 404 })
  return reponseAtom(fluxAtom(lang))
}
