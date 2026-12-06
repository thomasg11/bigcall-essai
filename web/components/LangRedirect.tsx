'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { LOCALES, type Locale } from '@/lib/i18n'
import { homePath } from '@/lib/routes'

// Première langue du navigateur que le site connaît ; l'anglais sinon.
function preferredLocale(): Locale {
  const langs = navigator.languages?.length ? navigator.languages : [navigator.language]
  for (const tag of langs) {
    const base = tag.toLowerCase().split('-')[0]
    const match = LOCALES.find((l) => l === base)
    if (match) return match
  }
  return 'en'
}

export function LangRedirect() {
  const router = useRouter()
  useEffect(() => {
    router.replace(homePath(preferredLocale()))
  }, [router])
  return null
}
