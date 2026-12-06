// Page d'un projet et page d'une personne : tuiles, actions, étape suivante, faits. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { actionsProjet, faitsPersonne, manquePourSuivante, tuilesCharte } from '../lib/projets/page.mjs'
import { compteValide } from '../lib/projets/valider.mjs'

const energie = {
  objectif: { mesure: 'foyers_non_servi', zone: '*', sens: 'moins', agregat: 'pire_episode' },
  gardeFous: [{ nom: 'foyers', mesure: 'foyers_non_servi', portee: 'zone' }, { nom: 'activité', mesure: 'activite_coupee', portee: 'total' }],
}

test('tuilesCharte : objectif puis un garde-fou par entrée de la charte', () => {
  assert.deepEqual(tuilesCharte(energie).map((t) => `${t.genre}:${t.mesure}:${t.portee}`), [
    'objectif:foyers_non_servi:total', 'garde_fou:foyers_non_servi:zone', 'garde_fou:activite_coupee:total',
  ])
  assert.equal(tuilesCharte({ ...energie, gardeFous: [] }).length, 1)
  assert.equal(tuilesCharte({ ...energie, gardeFous: [...energie.gardeFous, energie.gardeFous[0]] }).length, 4)
  assert.throws(() => tuilesCharte({ objectif: null }), /sans objectif/)
  assert.throws(() => tuilesCharte({ ...energie, gardeFous: [{ mesure: 'x', portee: 'partout' }] }), /portée inconnue/)
})

test('actionsProjet : honnête sur l’état (dépôt, charte, signature, ouverture)', () => {
  const etat = (e) => actionsProjet(e).map((a) => `${a.cle}:${a.etat}:${a.raison ?? ''}`)
  assert.deepEqual(etat({ charte: { signee: false, ouvert: false }, depot: null }), ['agent:apercu:', 'suivre:disponible:', 'rejoindre:attente:depot'])
  assert.deepEqual(etat({ charte: null, depot: null }), ['agent:absent:', 'suivre:disponible:', 'rejoindre:attente:depot'])
  assert.equal(etat({ charte: { signee: false, ouvert: false }, depot: 'a/b' })[2], 'rejoindre:attente:signature')
  assert.equal(etat({ charte: { signee: true, ouvert: false }, depot: 'a/b' })[2], 'rejoindre:attente:ouverture')
  assert.deepEqual(etat({ charte: { signee: true, ouvert: true }, depot: 'a/b' }), ['agent:disponible:', 'suivre:disponible:', 'rejoindre:disponible:'])
})

test('manquePourSuivante : l’étape en cours, la question en suspens, ou rien', () => {
  assert.equal(manquePourSuivante({ courante: 3 }, null), 'charte_signee')
  assert.equal(manquePourSuivante({ courante: 2 }, { etape: 'charte_redigee' }), 'suspens')
  assert.equal(manquePourSuivante({ courante: 3 }, { etape: 'charte_redigee' }), 'charte_signee')
  assert.equal(manquePourSuivante({ courante: 7 }, null), null)
  assert.throws(() => manquePourSuivante({ courante: 9 }, null), /étape/)
})

test('compteValide : identifiant GitHub seulement', () => {
  for (const ok of ['tom06700', 'a', 'ada-l', 'A1-b2']) assert.ok(compteValide(ok), ok)
  for (const ko of ['', '-ada', 'ada-', 'a--b', 'ada/..', '@ada', 'a'.repeat(40), 'é', 'ada lovelace', 42]) assert.ok(!compteValide(ko), String(ko))
})

test('faitsPersonne : ses projets, ses entrées, ses décisions, jamais celles des autres', () => {
  const projets = [
    { slug: 'energie', participants: [{ compte: 'ada', role: { fr: 'porteuse', en: 'lead' }, arrivee: '2026-12-04' }] },
    { slug: 'eau-2', participants: [{ compte: 'ada', role: { fr: 'aide', en: 'helper' }, arrivee: '2026-12-01' }, { compte: 'bob', role: { fr: 'x', en: 'x' }, arrivee: '2026-12-02' }] },
  ]
  const fil = [
    { date: '2026-12-04', ordre: 2, type: 'decision', qui: 'ada', projet: 'energie' },
    { date: '2026-12-03', ordre: 1, type: 'arrivee', qui: 'ada', projet: 'eau-2' },
    { date: '2026-12-03', ordre: 1, type: 'decision', qui: 'bob', projet: 'eau-2' },
  ]
  const f = faitsPersonne('ada', { projets, fil, admis: ['bob', 'ada'], releve: '2026-12-04', jours: 7 })
  assert.equal(f.arrivee, '2026-12-01')
  assert.deepEqual(f.projets.map((p) => p.slug), ['energie', 'eau-2'])
  assert.equal(f.decisions.length, 1)
  assert.equal(f.entrees.length, 2)
  assert.equal(f.reglesAdmises, 1)
  assert.equal(f.releve.length, 7)
  assert.deepEqual(f.releve.slice(-2).map((p) => p.n), [1, 1])
  assert.throws(() => faitsPersonne('eve', { projets, fil, releve: '2026-12-04' }), /aucun projet/)
})
