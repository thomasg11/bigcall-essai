// Ordre des projets (accueil et page Projets). `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { listeProjets } from '../lib/projets/ordre.mjs'

const vue = (slug, personnes, commits, titre = slug) => ({
  projet: { slug, titre: { fr: titre, en: titre }, participants: Array.from({ length: personnes }, (_, i) => ({ compte: `p${i}` })) },
  activite: commits === null ? null : [{ jour: '2026-12-03', n: commits }, { jour: '2026-12-04', n: 0 }],
})
const ordre = (vues, fil = [], locale = 'fr', garder) => listeProjets(vues, fil, locale, garder).map((v) => v.projet.slug)

test('plus de personnes d’abord', () => {
  assert.deepEqual(ordre([vue('a', 1, 9), vue('b', 3, 0), vue('c', 2, 0)]), ['b', 'c', 'a'])
})

test('à égalité de personnes : activité sur 30 jours, activité indisponible comptée zéro', () => {
  assert.deepEqual(ordre([vue('a', 1, 2), vue('b', 1, 7), vue('c', 1, null)]), ['b', 'a', 'c'])
})

test('puis la dernière nouvelle la plus récente, puis le nom', () => {
  const fil = [{ projet: 'a', date: '2026-11-01' }, { projet: 'b', date: '2026-12-01' }, { projet: null, date: '2026-12-04' }]
  assert.deepEqual(ordre([vue('a', 1, 0), vue('b', 1, 0)], fil), ['b', 'a'])
  assert.deepEqual(ordre([vue('z', 1, 0, 'Zèbre'), vue('y', 1, 0, 'Eau 10'), vue('x', 1, 0, 'Eau 2')]), ['x', 'y', 'z'])
})

test('filtre sans changer l’ordre, et sans modifier l’entrée', () => {
  const vues = [vue('a', 1, 0), vue('b', 2, 0), vue('c', 3, 0)]
  assert.deepEqual(ordre(vues, [], 'fr', (v) => v.projet.slug !== 'b'), ['c', 'a'])
  assert.deepEqual(vues.map((v) => v.projet.slug), ['a', 'b', 'c'])
})
