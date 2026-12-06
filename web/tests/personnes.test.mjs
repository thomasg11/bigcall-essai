// Les personnes avec et sans registre des essais : fusion sans tenir compte de la casse, sans doublon,
// sans points ni classement. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { personnes } from '../lib/projets/calculs.mjs'
import { faitsPersonne } from '../lib/projets/page.mjs'

const role = { fr: 'participant', en: 'participant' }
const projets = [
  { slug: 'energie', participants: [{ compte: 'tom06700', role, arrivee: '2026-11-20' }, { compte: 'Ada-Lovelace', role, arrivee: '2026-12-01' }] },
  { slug: 'eau-2', participants: [{ compte: 'tom06700', role, arrivee: '2026-11-25' }] },
]
const fil = [{ date: '2026-12-02', ordre: 1, type: 'decision', qui: 'tom06700', projet: 'energie' }]
const essai = (auteur, quand, statut = 'rejetée', defi = 'energie') => ({ defi, auteur, quand, statut })

test('sans registre : exactement les personnes d’aujourd’hui, aucun essai', () => {
  const sans = personnes(projets, fil, [])
  assert.deepEqual(sans, personnes(projets, fil, [], []))
  assert.deepEqual(sans.map((p) => [p.compte, p.arrivee, p.projets.length, p.decisions, p.reglesAdmises, p.essais]), [
    ['tom06700', '2026-11-20', 2, 1, 0, 0],
    ['Ada-Lovelace', '2026-12-01', 1, 0, 0, 0],
  ])
})

test('avec registre : l’auteur d’un essai apparaît, une seule fois, quelle que soit la casse', () => {
  const inscrits = [
    essai('ada-lovelace', '2026-12-03T09:00:00Z'),
    essai('ADA-LOVELACE', '2026-12-04T09:00:00Z', 'promue'),
    essai('grace', '2026-12-04T23:30:00-02:00', 'forme'),
    essai('Grace', '2026-12-06T08:00:00Z', 'quota', 'eau-2'),
  ]
  const liste = personnes(projets, fil, ['ADA-lovelace'], inscrits)
  assert.deepEqual(liste.map((p) => p.compte), ['tom06700', 'Ada-Lovelace', 'grace'])
  const ada = liste[1]
  assert.equal(ada.essais, 2)
  assert.equal(ada.reglesAdmises, 1)
  assert.equal(ada.arrivee, '2026-12-01')
  const grace = liste[2]
  assert.deepEqual(grace.projets, [])
  assert.equal(grace.essais, 2)
  assert.equal(grace.decisions, 0)
  // Le premier essai, en date UTC : 23:30 à -02:00 tombe le 5.
  assert.equal(grace.arrivee, '2026-12-05')
  // Aucun champ de points, de rang ou de score.
  for (const p of liste) assert.deepEqual(Object.keys(p).sort(), ['arrivee', 'compte', 'decisions', 'essais', 'projets', 'reglesAdmises'])
})

test('deux participants qui ne diffèrent que par la casse sont une seule personne', () => {
  const p2 = [projets[0], { slug: 'eau-2', participants: [{ compte: 'ada-lovelace', role, arrivee: '2026-11-30' }] }]
  const liste = personnes(p2, [], [])
  assert.deepEqual(liste.map((p) => [p.compte, p.arrivee, p.projets.length]), [['tom06700', '2026-11-20', 1], ['Ada-Lovelace', '2026-11-30', 2]])
})

test('faitsPersonne : une personne venue du registre seul a sa page, ses essais et son relevé', () => {
  const inscrits = [essai('grace', '2026-12-03T09:00:00Z', 'forme'), essai('Grace', '2026-12-04T09:00:00Z', 'promue'), essai('tom06700', '2026-12-04T10:00:00Z')]
  const f = faitsPersonne('grace', { projets, fil, admis: ['Grace'], releve: '2026-12-04', jours: 3, inscrits })
  assert.deepEqual(f.projets, [])
  assert.equal(f.arrivee, '2026-12-03')
  assert.equal(f.essais, 2)
  assert.equal(f.reglesAdmises, 1)
  assert.deepEqual(f.releve.map((p) => p.n), [0, 1, 1])
  assert.throws(() => faitsPersonne('eve', { projets, fil, releve: '2026-12-04', inscrits }), /aucun projet/)
})

test('faitsPersonne : sans registre, rien ne change pour un participant', () => {
  const sans = faitsPersonne('tom06700', { projets, fil, admis: [], releve: '2026-12-04', jours: 7 })
  const vide = faitsPersonne('tom06700', { projets, fil, admis: [], releve: '2026-12-04', jours: 7, inscrits: [] })
  assert.deepEqual(sans, vide)
  assert.equal(sans.essais, 0)
  assert.equal(sans.arrivee, '2026-11-20')
  assert.equal(sans.projets.length, 2)
})

// --- preuve « rien ne change sans registre », sur les vraies données du dépôt --------------------------
// L'ancienne fonction (avant le registre), recopiée telle quelle : sur projets/, la nouvelle rend les mêmes
// fiches, champ pour champ, avec seulement « essais: 0 » en plus.
import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { validerProjet } from '../lib/projets/valider.mjs'
import { ecartsAvecResultats } from '../lib/registre/registre.mjs'

function anciennesPersonnes(projets, fil, admis = []) {
  const parCompte = new Map()
  for (const p of projets) {
    for (const x of p.participants) {
      const fiche = parCompte.get(x.compte) ?? { compte: x.compte, arrivee: x.arrivee, projets: [] }
      fiche.projets.push({ slug: p.slug, role: x.role, arrivee: x.arrivee })
      if (x.arrivee < fiche.arrivee) fiche.arrivee = x.arrivee
      parCompte.set(x.compte, fiche)
    }
  }
  return [...parCompte.values()]
    .map((f) => ({ ...f, decisions: fil.filter((n) => n.type === 'decision' && n.qui === f.compte).length, reglesAdmises: admis.filter((a) => a === f.compte).length }))
    .sort((a, b) => a.arrivee.localeCompare(b.arrivee) || a.compte.localeCompare(b.compte))
}

const racine = fileURLToPath(new URL('../../', import.meta.url))
const vraisProjets = () => readdirSync(`${racine}projets`, { withFileTypes: true }).filter((d) => d.isDirectory())
  .map((d) => validerProjet(JSON.parse(readFileSync(`${racine}projets/${d.name}/projet.json`, 'utf8')), d.name))

test('vraies données : sans registre, les personnes sont celles d’avant, champ pour champ', () => {
  const projets = vraisProjets()
  const fil = projets.flatMap((p) => JSON.parse(readFileSync(`${racine}projets/${p.slug}/journal.json`, 'utf8')).nouvelles
    .map((n) => ({ ...n, projet: p.slug })))
  const avant = anciennesPersonnes(projets, fil, [])
  assert.ok(avant.length > 0)
  assert.deepEqual(personnes(projets, fil, []), avant.map((p) => ({ ...p, essais: 0 })))
  for (const p of avant) {
    const f = faitsPersonne(p.compte, { projets, fil, admis: [], releve: '2026-12-04' })
    assert.equal(f.essais, 0)
    assert.equal(f.arrivee, p.arrivee)
  }
})

test('vraies données : un registre vide concorde avec site/donnees.json', () => {
  const donnees = JSON.parse(readFileSync(`${racine}site/donnees.json`, 'utf8'))
  assert.deepEqual(ecartsAvecResultats({ defis: [] }, donnees.defis), [])
})

test('faitsPersonne : un essai écarté compte comme un essai, jamais comme une règle admise', () => {
  const inscrits = [essai('grace', '2026-12-04T09:00:00Z', 'écartée')]
  const admis = inscrits.filter((i) => i.statut === 'promue').map((i) => i.auteur) // même calcul que lib/projets/tableau.ts
  const f = faitsPersonne('grace', { projets, fil, admis, releve: '2026-12-04', jours: 1, inscrits })
  assert.equal(f.essais, 1)
  assert.equal(f.reglesAdmises, 0)
})
