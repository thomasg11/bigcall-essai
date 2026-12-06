// Machine à états des menus de l'en-tête (survol, clic qui épingle, fermetures). `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DELAI_FERMETURE, DELAI_OUVERTURE, estOuvert, suivant } from '../lib/menus/survol.mjs'

const rejouer = (evenements, depart = 'ferme') => evenements.reduce(suivant, depart)

test('le survol ouvre puis referme', () => {
  assert.equal(rejouer(['survolEntree']), 'survol')
  assert.equal(rejouer(['survolEntree', 'survolSortie']), 'ferme')
})

test('un clic épingle : la sortie de la souris ne ferme plus', () => {
  assert.equal(rejouer(['clic']), 'epingle')
  assert.equal(rejouer(['survolEntree', 'clic']), 'epingle', 'clic sur un menu ouvert au survol')
  assert.equal(rejouer(['survolEntree', 'clic', 'survolSortie']), 'epingle')
  assert.equal(rejouer(['clic', 'survolEntree', 'survolSortie']), 'epingle')
})

test('un second clic, Échap, un clic ailleurs ou un autre menu ferment', () => {
  for (const fin of ['clic', 'echap', 'clicAilleurs', 'autreOuvert']) {
    assert.equal(rejouer(['clic', fin]), 'ferme', fin)
  }
  assert.equal(rejouer(['survolEntree', 'autreOuvert']), 'ferme')
})

test('les événements sans effet laissent l’état tel quel', () => {
  assert.equal(rejouer(['survolSortie']), 'ferme')
  assert.equal(rejouer(['echap']), 'ferme')
})

test('estOuvert et délais d’intention', () => {
  assert.deepEqual(['ferme', 'survol', 'epingle'].map(estOuvert), [false, true, true])
  assert.ok(DELAI_OUVERTURE >= 80 && DELAI_OUVERTURE <= 120)
  assert.ok(DELAI_FERMETURE >= 250 && DELAI_FERMETURE <= 300)
})

test('état ou événement inconnu : erreur explicite', () => {
  assert.throws(() => suivant('entrouvert', 'clic'), /état inconnu/)
  assert.throws(() => suivant('ferme', 'double'), /événement inconnu/)
})
