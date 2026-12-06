import { type Locale, fill, getMessages } from '@/lib/i18n'

// La marque « soutien » : un petit signe neutre et un mot, dans la couleur de la catégorie « personnes ».
// Jamais de jaune (le jaune reste le signal) ; aucun effet ailleurs que sur l'affichage.
export function MarqueSoutien({ locale }: { locale: Locale }) {
  const s = getMessages(locale).soutiensPage
  return (
    <span className="marque-soutien" title={fill(s.marqueTitre)}>
      <svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true" focusable="false">
        <path d="M5 1 9 5 5 9 1 5z" />
      </svg>
      {s.marque}
    </span>
  )
}
