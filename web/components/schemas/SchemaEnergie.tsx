import type { Messages } from '@/lib/i18n'

// Le problème d'Énergie, d'après defis/energie (README, simulateur, charte v2) : deux quartiers (Nord, Sud),
// chacun avec sa production solaire, ses foyers et son activité ; une batterie partagée ; un achat au réseau
// plafonné par un contrat ; une vague de froid qui fait monter le chauffage et baisser la production. Les
// foyers passent avant l'activité. Aucun chiffre : le schéma montre des rôles, pas des valeurs.
// État fixe (sans animation) : la vague de froid est là, la batterie est basse, un foyer manque (jaune).
// Avec animation : une boucle lente de 16 s, temps calme puis vague de froid.

type Textes = Messages['schemas']['energie']

const MAISONS = [0, 1, 2]

function Maison({ x, y, manque }: { x: number; y: number; manque?: boolean }) {
  return (
    <path
      className={manque ? 'sc-maison sc-maison-manque' : 'sc-maison'}
      d={`M${x} ${y + 30}v-17l15-13 15 13v17z`}
    />
  )
}

function Quartier({ x, nom, t, manque }: { x: number; nom: string; t: Textes; manque: boolean }) {
  return (
    <g>
      <rect className="sc-cadre" x={x} y={110} width={196} height={238} rx={14} />
      <text className="sc-nom" x={x + 18} y={140}>
        {nom}
      </text>
      <g className="sc-soleil">
        <circle cx={x + 158} cy={140} r={11} />
        {[0, 60, 120, 180, 240, 300].map((a) => (
          <line key={a} x1={x + 158} y1={124} x2={x + 158} y2={119} transform={`rotate(${a} ${x + 158} 140)`} />
        ))}
      </g>
      {MAISONS.map((i) => (
        <Maison key={i} x={x + 24 + i * 52} y={186} manque={manque && i === 2} />
      ))}
      <text className="sc-petit" x={x + 24} y={238}>
        {t.foyers}
      </text>
      <path className="sc-atelier" d={`M${x + 24} 316v-26l20 -12v12l20-12v12l20-12v12l20-12v38z`} />
      <text className="sc-petit" x={x + 24} y={336}>
        {t.activite}
      </text>
    </g>
  )
}

export function SchemaEnergie({ t, id }: { t: Textes; id: string }) {
  return (
    <svg className="schema schema-energie" viewBox="0 0 600 372" role="img" aria-labelledby={`${id}-t ${id}-d`}>
      <title id={`${id}-t`}>{t.titre}</title>
      <desc id={`${id}-d`}>{t.desc}</desc>
      {/* La vague de froid : des lignes de vent sur les deux quartiers. */}
      <g className="sc-froid">
        <path d="M24 72c40-10 80 10 120 0s80-10 120 0" />
        <path d="M60 92c40-10 80 10 120 0s80-10 120 0" />
        <path d="M336 72c40-10 80 10 120 0s80-10 120 0" />
        <path d="M300 92c40-10 80 10 120 0s80-10 120 0" />
        <text className="sc-etiquette" x={24} y={40}>
          {t.froid}
        </text>
      </g>
      {/* Le contrat d'achat : une arrivée du réseau, plafonnée (la barre). */}
      <text className="sc-etiquette" x={300} y={22} textAnchor="middle">
        {t.contrat}
      </text>
      <line className="sc-plafond" x1={284} y1={36} x2={316} y2={36} />
      <path className="sc-fil" d="M300 40v104" />
      <path className="sc-courant" d="M300 40v104" />
      {/* Le bus entre les quartiers, et la batterie partagée au milieu. */}
      <path className="sc-fil" d="M220 144h160" />
      <path className="sc-courant" d="M300 144h-80" />
      <path className="sc-courant" d="M300 144h80" />
      <path className="sc-fil" d="M300 144v26" />
      <g className="sc-batterie">
        <rect x={286} y={164} width={28} height={8} rx={3} />
        <rect x={266} y={172} width={68} height={92} rx={10} />
        <rect className="sc-niveau" x={274} y={180} width={52} height={76} rx={5} />
      </g>
      <text className="sc-etiquette" x={300} y={290} textAnchor="middle">
        {t.batterie}
      </text>
      <Quartier x={24} nom={t.nord} t={t} manque={false} />
      <Quartier x={380} nom={t.sud} t={t} manque />
    </svg>
  )
}
