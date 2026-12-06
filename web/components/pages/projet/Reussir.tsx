import type { Charte } from '@/lib/chartes'
import { type Locale, fill, getMessages } from '@/lib/i18n'
import { type Tuile, tuilesCharte } from '@/lib/projets/page.mjs'

// « Ce qu'il faut réussir » : l'objectif et les garde-fous de la charte, en mots simples. Chaque tuile a
// son petit relevé : une aiguille qui descend (réduire), un plafond par zone, un plafond sur le total.
function Signe({ tuile, zones }: { tuile: Tuile; zones: number }) {
  if (tuile.genre === 'objectif') {
    return (
      <svg className="tuile-signe" viewBox="0 0 120 48" aria-hidden="true">
        <path className="ts-regle" d="M8 38h104" />
        {[8, 34, 60, 86, 112].map((x) => (
          <path key={x} className="ts-grad" d={`M${x} 38v-6`} />
        ))}
        <path className="ts-trace" d="M96 14H36" />
        <path className="ts-pointe" d="M44 7l-9 7 9 7" />
      </svg>
    )
  }
  const n = tuile.portee === 'zone' ? Math.max(zones, 2) : 1
  const largeur = tuile.portee === 'zone' ? 22 : 56
  const debut = 60 - (n * largeur + (n - 1) * 12) / 2
  return (
    <svg className="tuile-signe" viewBox="0 0 120 48" aria-hidden="true">
      <path className="ts-plafond" d="M6 12h108" />
      {Array.from({ length: n }, (_, i) => (
        <rect key={i} className="ts-barre" x={debut + i * (largeur + 12)} y={20} width={largeur} height={22} rx={3} />
      ))}
    </svg>
  )
}

export function Reussir({ charte, slug, locale }: { charte: Charte; slug: string; locale: Locale }) {
  const m = getMessages(locale)
  const r = m.projetPage.reussir
  const schema = (m.schemas as Record<string, { zone?: string }>)[slug]
  const phrase = (tuile: Tuile): string => {
    const connues = r.phrases as Record<string, { objectif: string; garde: string } | undefined>
    const p = connues[tuile.mesure] ?? {
      objectif: fill(r.generique.objectif, { mesure: tuile.mesure }),
      garde: fill(r.generique.garde, { mesure: tuile.mesure }),
    }
    if (tuile.genre === 'objectif') return `${p.objectif}.`
    return `${p.garde}${tuile.portee === 'zone' ? (schema?.zone ?? r.zoneDefaut) : r.total}.`
  }
  return (
    <section className="section pj-reussir" aria-labelledby="reussir-titre">
      <div className="wrap">
        <div className="section-tete">
          <h2 id="reussir-titre">{r.titre}</h2>
          <p className="section-intro">{r.intro}</p>
        </div>
        <ul className="tuiles" role="list">
          {tuilesCharte(charte).map((tuile, i) => (
            <li key={`${tuile.genre}-${tuile.mesure}-${i}`} className={`tuile tuile-${tuile.genre}`}>
              <Signe tuile={tuile} zones={2} />
              <h3 className="tuile-titre">{tuile.genre === 'objectif' ? r.objectifTitre : r.gardeFouTitre}</h3>
              <p className="tuile-texte">{phrase(tuile)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
