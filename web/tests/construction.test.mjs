// Variables de construction : chemin de base (GitHub Pages) et adresse du dépôt public. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ConfigInvalide, lienProfil, lienRejoindre, lienSoumettre, lireCheminDeBase, lireDepot } from '../lib/construction.mjs'

const invalide = (fn, nom) => assert.throws(fn, (e) => e instanceof ConfigInvalide && e.message.startsWith(nom))

test('chemin de base : absent ou vide, rien (rendu d’aujourd’hui)', () => {
  assert.equal(lireCheminDeBase(undefined), '')
  assert.equal(lireCheminDeBase(''), '')
})

test('chemin de base : « /nom » seulement', () => {
  assert.equal(lireCheminDeBase('/depot'), '/depot')
  assert.equal(lireCheminDeBase('/Mon.depot_2-x'), '/Mon.depot_2-x')
  for (const ko of ['depot', '/', '/depot/', '/a/b', '//depot', '/.', '/..', '/dé', '/a b', 'https://exemple.org/depot', '/a?b', '/a#b', `/${'a'.repeat(101)}`]) {
    invalide(() => lireCheminDeBase(ko), 'BASE_PATH')
  }
})

test('dépôt : absent ou vide, null (aucun lien vers GitHub)', () => {
  assert.equal(lireDepot(undefined), null)
  assert.equal(lireDepot(''), null)
})

test('dépôt : https://github.com/<compte>/<dépôt> et rien d’autre', () => {
  assert.deepEqual(lireDepot('https://github.com/exemple/depot'), {
    compte: 'exemple', nom: 'depot', chemin: 'exemple/depot', url: 'https://github.com/exemple/depot',
  })
  for (const ko of [
    'http://github.com/exemple/depot', 'https://github.com/exemple', 'https://github.com/exemple/depot/',
    'https://github.com/exemple/depot.git', 'https://github.com/exemple/depot/tree/main', 'https://gitlab.com/exemple/depot',
    'https://github.com.exemple.org/exemple/depot', 'https://github.com/-exemple/depot', 'https://github.com/exemple/..',
    'https://github.com/exemple/.', 'https://github.com/exemple/dé', 'exemple/depot', ' https://github.com/exemple/depot',
    'https://github.com/exemple/depot?x=1', 'https://github.com/exemple/depot#a', 'https://user@github.com/exemple/depot',
  ]) {
    invalide(() => lireDepot(ko), 'BIGCALL_DEPOT')
  }
})

test('liens vers le dépôt : formulaire Rejoindre, mode d’emploi des soumissions, profil', () => {
  const depot = lireDepot('https://github.com/exemple/depot')
  assert.equal(lienRejoindre(depot, 'eau-2'), 'https://github.com/exemple/depot/issues/new?template=rejoindre.yml&projet=eau-2')
  assert.equal(lienSoumettre(depot), 'https://github.com/exemple/depot/blob/HEAD/soumissions/README.md')
  assert.equal(lienProfil('Ada-Lovelace'), 'https://github.com/Ada-Lovelace')
  assert.throws(() => lienRejoindre(depot, 'eau 2&x=1'), /projet/)
  assert.throws(() => lienProfil('ada/..'), /compte/)
})
