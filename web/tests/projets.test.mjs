// Tests de la validation et des calculs du tableau de bord. Lanceur intégré à Node : `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync, existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ProjetInvalide, validerJournal, validerProjet, verifierAuteurs } from '../lib/projets/valider.mjs'
import { additionner, arrivees, compterParJour, compteurs, etapesDuProjet, fenetre, personnes, trierFil } from '../lib/projets/calculs.mjs'

function projet() {
  return {
    slug: 'energie', ordre: 1, type: 'mesurable',
    titre: { fr: 'Énergie', en: 'Energy' }, probleme: { fr: 'Enjeu.', en: 'Stake.' }, resume: { fr: 'Résumé.', en: 'Summary.' },
    defi: 'energie', en_suspens: null,
    participants: [{ compte: 'ada', role: { fr: 'porteuse', en: 'lead' }, arrivee: '2026-12-04' }],
  }
}

function journal() {
  return { nouvelles: [{ date: '2026-12-04', ordre: 1, type: 'decision', qui: 'ada', titre: { fr: 'a', en: 'a' }, detail: null }] }
}

const echoue = (fn, chemin) => assert.throws(fn, (e) => e instanceof ProjetInvalide && e.message.startsWith(chemin))

test('un projet bien formé passe et ressort en camelCase', () => {
  const p = validerProjet(projet(), 'energie')
  assert.equal(p.enSuspens, null)
  assert.equal(p.participants[0].compte, 'ada')
})

test('une clé inconnue, manquante ou mal typée nomme la clé fautive', () => {
  echoue(() => validerProjet({ ...projet(), etat: 'ouvert' }, 'energie'), 'projets/energie/projet.json.etat')
  const sansResume = Object.fromEntries(Object.entries(projet()).filter(([cle]) => cle !== 'resume'))
  echoue(() => validerProjet(sansResume, 'energie'), 'projets/energie/projet.json.resume')
  echoue(() => validerProjet({ ...projet(), titre: { fr: 'Énergie' } }, 'energie'), 'projets/energie/projet.json.titre.en')
  echoue(() => validerProjet({ ...projet(), type: 'enquete' }, 'energie'), 'projets/energie/projet.json.type')
  const mauvaiseDate = { ...projet(), participants: [{ ...projet().participants[0], arrivee: '2026-02-30' }] }
  echoue(() => validerProjet(mauvaiseDate, 'energie'), 'projets/energie/projet.json.participants[0].arrivee')
})

test('le slug suit le dossier, un compte ne figure qu\'une fois, sans « @ »', () => {
  echoue(() => validerProjet(projet(), 'eau-2'), 'projets/eau-2/projet.json.slug')
  const double = { ...projet(), participants: [...projet().participants, ...projet().participants] }
  echoue(() => validerProjet(double, 'energie'), 'projets/energie/projet.json.participants[1].compte')
  const arobase = { ...projet(), participants: [{ ...projet().participants[0], compte: '@ada' }] }
  echoue(() => validerProjet(arobase, 'energie'), 'projets/energie/projet.json.participants[0].compte')
})

test('une question en suspens nomme une étape connue', () => {
  const p = validerProjet({ ...projet(), en_suspens: { etape: 'charte_redigee', fr: 'x', en: 'y' } }, 'energie')
  assert.equal(p.enSuspens.etape, 'charte_redigee')
  echoue(() => validerProjet({ ...projet(), en_suspens: { etape: 'gagner', fr: 'x', en: 'y' } }, 'energie'), 'projets/energie/projet.json.en_suspens.etape')
})

test('journal : une décision sans auteur, une arrivée écrite à la main ou un auteur inconnu sont refusés', () => {
  assert.equal(validerJournal(journal(), 'j').length, 1)
  const sansAuteur = { nouvelles: [{ ...journal().nouvelles[0], qui: null }] }
  echoue(() => validerJournal(sansAuteur, 'j'), 'j.nouvelles[0].qui')
  const arrivee = { nouvelles: [{ ...journal().nouvelles[0], type: 'arrivee' }] }
  echoue(() => validerJournal(arrivee, 'j'), 'j.nouvelles[0].type')
  const nouvelles = validerJournal({ nouvelles: [{ ...journal().nouvelles[0], qui: 'bob' }] }, 'j')
  echoue(() => verifierAuteurs([{ fichier: 'j', nouvelles }], [validerProjet(projet(), 'energie')]), 'j.nouvelles[0].qui')
})

test('étapes : la première non franchie est la courante ; une question en suspens rouvre son étape', () => {
  const base = { aSimulateur: true, charte: { signeePar: null, ouvert: false }, aRegleAdmise: false, enSuspens: null }
  assert.equal(etapesDuProjet(base).courante, 3)
  assert.equal(etapesDuProjet({ ...base, enSuspens: { etape: 'charte_redigee' } }).courante, 2)
  assert.equal(etapesDuProjet({ ...base, charte: null }).courante, 2)
  // Ouvert sans signature : l'étape « ouvert » ne compte pas tant que la précédente manque.
  const r = etapesDuProjet({ ...base, charte: { signeePar: null, ouvert: true } })
  assert.deepEqual(r.franchies.slice(3, 5), [false, false])
  const tout = etapesDuProjet({ ...base, charte: { signeePar: 'ada', ouvert: true }, aRegleAdmise: true })
  assert.equal(tout.courante, 6, 'le vote n\'est jamais franchi : il n\'existe pas encore')
})

test('activité : trente jours jusqu\'à la fin incluse, les dates hors fenêtre sont ignorées', () => {
  const f = fenetre('2026-12-04')
  assert.equal(f.length, 30)
  assert.equal(f[0], '2026-11-05')
  assert.equal(f[29], '2026-12-04')
  const s = compterParJour(['2026-12-04', '2026-12-04', '2026-11-05', '2026-11-04', '2026-12-05'], '2026-12-04')
  assert.equal(s[29].n, 2)
  assert.equal(s[0].n, 1)
  assert.equal(s.reduce((t, p) => t + p.n, 0), 3)
  assert.equal(additionner([s, null]), null)
  assert.equal(additionner([s, s])[29].n, 4)
})

test('fil, compteurs et personnes viennent des fichiers', () => {
  const p = validerProjet(projet(), 'energie')
  const fil = trierFil([
    ...arrivees([p]),
    ...validerJournal(journal(), 'j').map((n) => ({ ...n, projet: 'energie' })),
    { date: '2026-12-04', ordre: 1, type: 'cap', qui: 'ada', projet: null, titre: { fr: 'b', en: 'b' }, detail: null },
  ])
  assert.deepEqual(fil.map((n) => n.type), ['decision', 'cap', 'arrivee'])
  assert.deepEqual(compteurs([p], fil), { projets: 1, participants: 1, decisions: 1 })
  assert.equal(personnes([p], fil)[0].decisions, 1)
})

// Les vrais fichiers du dépôt : la construction échouerait sur les mêmes erreurs.
test('les fichiers de projets/ du dépôt sont valides', () => {
  const racine = fileURLToPath(new URL('../../projets/', import.meta.url))
  const dossiers = readdirSync(racine, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name)
  assert.ok(dossiers.length > 0)
  const lire = (f) => JSON.parse(readFileSync(path.join(racine, f), 'utf8'))
  const projets = dossiers.map((d) => validerProjet(lire(`${d}/projet.json`), d))
  const journaux = dossiers.map((d) => ({ fichier: `${d}/journal.json`, nouvelles: validerJournal(lire(`${d}/journal.json`), d) }))
  if (existsSync(path.join(racine, 'journal.json'))) journaux.push({ fichier: 'journal.json', nouvelles: validerJournal(lire('journal.json'), 'journal.json') })
  verifierAuteurs(journaux, projets)
})
