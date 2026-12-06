import type { Messages } from '@/lib/i18n'

// Le problème d'Eau 2, d'après defis/eau-2 (README, simulateur, charte) : deux réservoirs, A (capacité 650)
// plus large que B (400) ; une crue commune puis une sécheresse ; ce qui déborde part dans un bassin tampon
// partagé, d'où l'on peut pomper l'eau vers les réservoirs ; un transfert possible entre A et B. Chaque
// réservoir sert, dans l'ordre, ses foyers, la rivière, puis l'agriculture. Aucun chiffre affiché.
// État fixe : la sécheresse, réservoirs bas, l'eau du tampon rendue, les foyers de B en manque (jaune).
// Avec animation : une boucle lente de 18 s, crue (le tampon se remplit) puis sécheresse (il se vide).

type Textes = Messages['schemas']['eau-2']

function Usages({ x, t, manque }: { x: number; t: Textes; manque: boolean }) {
  return (
    <g>
      <path className={manque ? 'sc-maison sc-maison-manque' : 'sc-maison'} d={`M${x} ${290}v-17l15-13 15 13v17z`} />
      <path className="sc-riviere" d={`M${x + 52} ${282}c6-7 12 7 18 0s12 7 18 0`} />
      <path className="sc-champ" d={`M${x + 104} ${290}l10-22M${x + 116} ${290}l10-22M${x + 128} ${290}l10-22`} />
      <text className="sc-petit" x={x} y={310}>
        {t.foyers}
      </text>
      <text className="sc-petit" x={x + 52} y={330}>
        {t.riviere}
      </text>
      <text className="sc-petit" x={x + 104} y={310}>
        {t.agriculture}
      </text>
    </g>
  )
}

export function SchemaEau2({ t, id }: { t: Textes; id: string }) {
  return (
    <svg className="schema schema-eau" viewBox="0 0 600 372" role="img" aria-labelledby={`${id}-t ${id}-d`}>
      <title id={`${id}-t`}>{t.titre}</title>
      <desc id={`${id}-d`}>{t.desc}</desc>
      {/* Le temps qu'il fait : la crue (pluie) puis la sécheresse (soleil). */}
      <g className="sc-crue">
        <path className="sc-nuage" d="M276 44a14 14 0 0 1 4-27 18 18 0 0 1 34 2 13 13 0 0 1 8 25z" />
        <path className="sc-pluie" d="M284 54l-4 10M300 54l-4 10M316 54l-4 10" />
        <text className="sc-etiquette" x={340} y={40}>
          {t.crue}
        </text>
      </g>
      <g className="sc-secheresse">
        <circle cx={300} cy={36} r={12} />
        {[0, 60, 120, 180, 240, 300].map((a) => (
          <line key={a} x1={300} y1={19} x2={300} y2={14} transform={`rotate(${a} 300 36)`} />
        ))}
        <text className="sc-etiquette" x={340} y={40}>
          {t.secheresse}
        </text>
      </g>
      {/* Réservoir A, le plus grand, et réservoir B. */}
      <rect className="sc-eau sc-eau-a" x={52} y={96} width={168} height={124} rx={6} />
      <path className="sc-cuve" d="M44 84v124a20 20 0 0 0 20 20h144a20 20 0 0 0 20-20V84" />
      <text className="sc-nom" x={44} y={70}>
        {t.a}
      </text>
      <rect className="sc-eau sc-eau-b" x={420} y={120} width={124} height={100} rx={6} />
      <path className="sc-cuve" d="M412 108v100a20 20 0 0 0 20 20h104a20 20 0 0 0 20-20V108" />
      <text className="sc-nom" x={412} y={94}>
        {t.b}
      </text>
      {/* Le transfert entre A et B, dans les deux sens. */}
      <path className="sc-fil" d="M228 168h184" />
      <path className="sc-fleche" d="M238 160l-10 8 10 8M402 160l10 8-10 8" />
      <text className="sc-petit" x={320} y={158} textAnchor="middle">
        {t.transfert}
      </text>
      {/* Le bassin tampon partagé, en contrebas : il reçoit le débordement et peut le rendre. */}
      <path className="sc-fil" d="M228 96c40 0 40 150 46 150M412 120c-40 0-40 126-46 126" />
      <path className="sc-courant sc-descend" d="M228 96c40 0 40 150 46 150M412 120c-40 0-40 126-46 126" />
      <path className="sc-courant sc-remonte" d="M274 246c-6 0-6-150-46-150M366 246c6 0 6-126 46-126" />
      <rect className="sc-eau sc-eau-tampon" x={270} y={232} width={100} height={40} rx={6} />
      <path className="sc-cuve" d="M262 222v42a14 14 0 0 0 14 14h88a14 14 0 0 0 14-14v-42" />
      <text className="sc-etiquette" x={320} y={302} textAnchor="middle">
        {t.tampon}
      </text>
      {/* Ce que chaque réservoir sert, dans l'ordre : foyers, rivière, agriculture. */}
      <path className="sc-fil" d="M59 228v24M427 228v24" />
      <Usages x={44} t={t} manque={false} />
      <Usages x={412} t={t} manque />
    </svg>
  )
}
