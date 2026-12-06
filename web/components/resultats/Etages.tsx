import { fill, type Messages } from '@/lib/i18n'
import type { EtageCache, EtagePublic, Lecture } from '@/lib/resultats/valider.mjs'
import { brut, lieuCede, motif, nomCharte, raison, signe } from '@/lib/resultats/texte'
import { Bilan, ObjectifLu } from './Bilan'

type Ton = 'oui' | 'non' | 'neutre'

function Resultat({ ton, children }: { ton: Ton; children: string }) {
  return <span className={`resultat resultat-${ton}`}>{children}</span>
}

function admission(etage: { admis: boolean; motif: string }, m: Messages) {
  const e = m.results.etages
  return etage.admis ? (
    <Resultat ton="oui">{e.admise}</Resultat>
  ) : (
    <Resultat ton="non">{fill(e.nonAdmise, { motif: motif(etage.motif, m) })}</Resultat>
  )
}

const garde = (nom: string, m: Messages) => nomCharte(nom, m)

function RejetPublic({ p, m }: { p: EtagePublic; m: Messages }) {
  const e = m.results.etages
  const lieux = [
    p.scenario ? fill(e.rejetScenario, { scenario: brut(p.scenario) }) : null,
    p.jour !== null ? fill(e.rejetJour, { jour: String(p.jour) }) : null,
  ].filter((x): x is string => x !== null)
  return (
    <p className="rejet">
      {[e.rejet, ...lieux].join(', ')}
      {p.raison ? (
        <>
          {'. '}
          <span className="raison">{fill(e.raison, { raison: raison(p.raison, m) })}</span>
        </>
      ) : null}
    </p>
  )
}

interface EtagePublicProps {
  p: EtagePublic
  lecture: Lecture | null
  m: Messages
  id: string
}

export function EtagePublicBloc({ p, lecture, m, id }: EtagePublicProps) {
  const e = m.results.etages
  return (
    <section className="etage">
      <h5>
        {e.public} {admission(p, m)}
      </h5>
      <p className="note">{e.publicNote}</p>
      {p.motif === "rejet à l'exécution" ? <RejetPublic p={p} m={m} /> : null}
      {lecture ? <ObjectifLu lecture={lecture} m={m} /> : null}
      {p.cedes.length ? (
        <ul className="cedes">
          {p.cedes.map((c) => (
            <li key={`${c.gardeFou}:${c.zone}:${c.scenario}`}>
              {fill(m.results.cedes.public, {
                garde: garde(c.gardeFou, m),
                lieu: lieuCede(c.zone, m),
                scenario: brut(c.scenario),
                avant: String(c.avant),
                apres: String(c.apres),
                ecart: signe(c.apres - c.avant),
              })}
            </li>
          ))}
        </ul>
      ) : null}
      {lecture ? <Bilan lecture={lecture} aCandidat={p.aCandidat} m={m} id={id} /> : null}
    </section>
  )
}

function NonJoue({ titre, m }: { titre: string; m: Messages }) {
  return (
    <section className="etage">
      <h5>
        {titre} <Resultat ton="neutre">{m.results.etages.nonJoue}</Resultat>
      </h5>
      <p className="note">{m.results.etages.arret}</p>
    </section>
  )
}

// Étage caché : l'admission, le motif, les garde-fous cédés par zone. Aucun chiffre, aucun scénario.
export function EtageCacheBloc({ c, m }: { c: EtageCache | null; m: Messages }) {
  const e = m.results.etages
  if (!c) return <NonJoue titre={e.cache} m={m} />
  return (
    <section className="etage">
      <h5>
        {e.cache} {admission(c, m)}
      </h5>
      {c.raison ? <p className="rejet">{fill(e.raison, { raison: raison(c.raison, m) })}</p> : null}
      {c.cedes.length ? (
        <ul className="cedes">
          {c.cedes.map((x) => (
            <li key={`${x.gardeFou}:${x.zone}`}>
              {fill(m.results.cedes.cache, { garde: garde(x.gardeFou, m), lieu: lieuCede(x.zone, m) })}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="note">{e.secret}</p>
    </section>
  )
}

// Réserve muette : confirmée ou non, rien d'autre.
export function EtageReserveBloc({ r, m }: { r: { admis: boolean } | null; m: Messages }) {
  const e = m.results.etages
  if (!r) return <NonJoue titre={e.reserve} m={m} />
  return (
    <section className="etage">
      <h5>
        {e.reserve}{' '}
        <Resultat ton={r.admis ? 'oui' : 'non'}>{r.admis ? e.confirmee : e.nonConfirmee}</Resultat>
      </h5>
      <p className="note">{e.muette}</p>
    </section>
  )
}
