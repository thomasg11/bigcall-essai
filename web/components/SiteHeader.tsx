import Link from 'next/link'
import { MarqueBigCall } from './MarqueBigCall'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { homePath } from '@/lib/routes'
import { LangSwitch } from './LangSwitch'
import { menusNav } from './menus/menusNav'
import { Navigation } from './Navigation'
import { Bandeau } from './tableau/Bandeau'

interface SiteHeaderProps {
  locale: Locale
}

export function SiteHeader({ locale }: SiteHeaderProps) {
  const m = getMessages(locale)
  return (
    <>
      <Bandeau locale={locale} />
      <header className="entete" data-inertable="">
        <div className="wrap entete-ligne">
          <Link className="marque" href={homePath(locale)} aria-label={fill(m.nav.accueil)}>
            <MarqueBigCall />
          </Link>
          <Navigation {...menusNav(locale)} />
          <LangSwitch locale={locale} />
        </div>
      </header>
    </>
  )
}
