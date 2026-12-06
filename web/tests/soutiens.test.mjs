// Soutiens : schéma, tris de la page, et garantie que rien d'autre n'en dépend. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { comptesSoutiens, MESSAGE_MAX, trierSoutiens, validerSoutiens } from '../lib/projets/soutiens.mjs'
import { listeProjets } from '../lib/projets/ordre.mjs'
import { personnes } from '../lib/projets/calculs.mjs'

const v = (...soutiens) => validerSoutiens({ soutiens })

test('liste vide acceptée ; forme générale vérifiée', () => {
  assert.deepEqual(v(), [])
  assert.throws(() => validerSoutiens([]), /soutiens\.json/)
  assert.throws(() => validerSoutiens({ soutiens: [], logos: [] }), /logos/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', nature: 'x' }), /soutiens\[0\]\.nature/)
  assert.throws(() => v({ date: '2026-13-01', nom: 'A' }), /soutiens\[0\]\.date/)
})

test('identité : nom ou compte, ou anonyme sans rien qui nomme', () => {
  assert.equal(v({ date: '2026-12-04', compte: 'tom06700' })[0].compte, 'tom06700')
  assert.throws(() => v({ date: '2026-12-04' }), /soutiens\[0\]\.nom/)
  assert.throws(() => v({ date: '2026-12-04', compte: '@tom' }), /\.compte/)
  assert.equal(v({ date: '2026-12-04', anonyme: true })[0].nom, null)
  assert.throws(() => v({ date: '2026-12-04', anonyme: true, nom: 'A' }), /\.nom/)
  assert.throws(() => v({ date: '2026-12-04', anonyme: true, logo: 'a.svg' }), /\.logo/)
})

test('message borné, sans adresse ni caractère de contrôle', () => {
  assert.equal(v({ date: '2026-12-04', nom: 'A', message: '  Merci  ' })[0].message, 'Merci')
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', message: 'x'.repeat(MESSAGE_MAX + 1) }), /\.message.*140/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', message: 'voir https://exemple.org' }), /\.message.*adresse/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', message: 'deux\nlignes' }), /\.message/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A B' }), /\.nom/)
})

test('logo : fichier local seulement', () => {
  assert.equal(v({ date: '2026-12-04', nom: 'A', logo: 'acme.svg' })[0].logo, 'acme.svg')
  for (const logo of ['https://x.org/a.svg', '//x.org/a.svg', '../a.svg', 'dossier/a.svg', 'a.gif', 'A.svg']) {
    assert.throws(() => v({ date: '2026-12-04', nom: 'A', logo }), /\.logo/, logo)
  }
})

test('montant : devise et accord de publication obligatoires, rien sans montant', () => {
  const s = v({ date: '2026-12-04', nom: 'A', montant: 25, devise: 'EUR', montant_public: false })[0]
  assert.deepEqual([s.montant, s.devise, s.montantPublic], [25, 'EUR', false])
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', montant: 25, devise: 'EUR' }), /montant_public/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', montant: 25, montant_public: true }), /\.devise/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', montant: -1, devise: 'EUR', montant_public: true }), /\.montant/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', montant: 1.005, devise: 'EUR', montant_public: true }), /\.montant/)
  assert.throws(() => v({ date: '2026-12-04', nom: 'A', montant_public: true }), /montant_public/)
})

test('tris : « derniers » par date ; « grands » ne classe que les montants publics', () => {
  const liste = v(
    { date: '2026-11-01', nom: 'Ancien', montant: 500, devise: 'EUR', montant_public: false },
    { date: '2026-12-01', nom: 'Petit', montant: 10, devise: 'EUR', montant_public: true },
    { date: '2026-12-03', nom: 'Récent' },
    { date: '2026-11-20', nom: 'Grand', montant: 100, devise: 'EUR', montant_public: true },
  )
  assert.deepEqual(trierSoutiens(liste, 'derniers').map((s) => s.nom), ['Récent', 'Petit', 'Grand', 'Ancien'])
  assert.deepEqual(trierSoutiens(liste, 'grands').map((s) => s.nom), ['Grand', 'Petit', 'Récent', 'Ancien'])
  assert.deepEqual(liste.map((s) => s.nom), ['Ancien', 'Petit', 'Récent', 'Grand'])
})

test('marque : les comptes nommés seulement, jamais un anonyme', () => {
  const liste = v({ date: '2026-12-04', compte: 'ada' }, { date: '2026-12-04', anonyme: true }, { date: '2026-12-04', nom: 'Sans compte' })
  assert.deepEqual([...comptesSoutiens(liste)], ['ada'])
})

test('l’ordre des projets et des contributeurs est le même avec et sans soutiens', () => {
  const participant = (compte, arrivee) => ({ compte, role: { fr: 'r', en: 'r' }, arrivee })
  const projets = [
    { slug: 'a', titre: { fr: 'A', en: 'A' }, participants: [participant('ada', '2026-12-02')] },
    { slug: 'b', titre: { fr: 'B', en: 'B' }, participants: [participant('bob', '2026-12-01'), participant('cy', '2026-12-03')] },
  ]
  const vues = projets.map((projet) => ({ projet, activite: [{ jour: '2026-12-04', n: 1 }] }))
  const fil = [{ projet: 'a', date: '2026-12-04', type: 'decision', qui: 'ada' }]
  // Les mêmes entrées, où chaque projet et chaque personne porterait l'information de soutien.
  const avecSoutien = (o) => JSON.parse(JSON.stringify(o).replaceAll('"compte":', '"soutien":true,"compte":'))
  const vuesSoutenues = vues.map((x) => ({ ...avecSoutien(x), soutiens: [{ compte: 'ada', montant: 1e6 }] }))
  const ordreProjets = (vs) => listeProjets(vs, fil, 'fr').map((x) => x.projet.slug)
  const ordrePersonnes = (ps) => personnes(ps, fil).map((p) => p.compte)
  assert.deepEqual(ordreProjets(vuesSoutenues), ordreProjets(vues))
  assert.deepEqual(ordrePersonnes(vuesSoutenues.map((x) => x.projet)), ordrePersonnes(projets))
  // Et le code des fonctions d'ordre ne lit pas les soutiens (commentaires mis à part).
  for (const f of ['../lib/projets/ordre.mjs', '../lib/projets/calculs.mjs']) {
    const code = readFileSync(fileURLToPath(new URL(f, import.meta.url)), 'utf8').replace(/\/\/.*$/gm, '').replace(/\/\*[\s\S]*?\*\//g, '')
    assert.doesNotMatch(code, /soutien/i, f)
  }
})
