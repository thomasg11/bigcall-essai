'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { LOCALES, type Locale, getMessages } from '@/lib/i18n'
import { memeEndroit } from '@/lib/routes'

interface LangSwitchProps {
  locale: Locale
}

// Le même endroit du site dans l'autre langue.
export function LangSwitch({ locale }: LangSwitchProps) {
  const pathname = usePathname() ?? ''
  const m = getMessages(locale)
  return (
    <nav className="langues" aria-label={m.langue.bascule}>
      <ul>
        {LOCALES.map((l) => {
          const t = getMessages(l).langue
          if (l === locale) {
            return (
              <li key={l}>
                <span className="langue-active" aria-current="true">
                  <span aria-hidden="true">{t.code}</span>
                  <span className="sr-only">{t.nom}</span>
                </span>
              </li>
            )
          }
          return (
            <li key={l}>
              <Link href={memeEndroit(pathname, locale, l)} hrefLang={l} lang={l} aria-label={t.lireDans}>
                {t.code}
              </Link>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
