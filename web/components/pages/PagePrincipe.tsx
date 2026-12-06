import { Appris } from '@/components/Appris'
import { Principe } from '@/components/Regle'
import type { Locale } from '@/lib/i18n'

// Le principe : la règle d'admission, le fonctionnement en quatre temps, ce qu'on a appris.
export function PagePrincipe({ locale }: { locale: Locale }) {
  return (
    <main id="contenu" tabIndex={-1} data-inertable="">
      <Principe locale={locale} />
      <Appris locale={locale} />
    </main>
  )
}
