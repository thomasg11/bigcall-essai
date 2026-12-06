// Cohérence entre la charte des données de résultats et la charte du dépôt. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { COMMANDE_REGENERER, ecartsCharte, messageEcart } from '../lib/resultats/coherence.mjs'

const objectif = (mesure) => ({ mesure, zone: '*', sens: 'moins', agregat: 'pire_episode' })
const charte = (champs = {}) => ({ version: '2', signeePar: null, ouvert: false, objectif: objectif('foyers_non_servi'), ...champs })

test('aucun écart quand les deux chartes concordent', () => {
  assert.deepEqual(ecartsCharte(charte(), charte()), [])
})

test('version et objectif périmés : chaque écart est nommé avec ses deux valeurs', () => {
  const perimee = charte({ version: '1', objectif: objectif('jours_critiques') })
  assert.deepEqual(ecartsCharte(perimee, charte()), [
    'version : données "1", charte "2"',
    'objectif.mesure : données "jours_critiques", charte "foyers_non_servi"',
  ])
})

test('une version numérique et une version texte égales concordent', () => {
  assert.deepEqual(ecartsCharte(charte({ version: 2 }), charte({ version: '2' })), [])
})

test('signature, ouverture et objectif absent sont comparés', () => {
  const ecarts = ecartsCharte(charte({ signeePar: 'tom06700', ouvert: true, objectif: null }), charte())
  assert.equal(ecarts.length, 6)
  assert.ok(ecarts[0].startsWith('signee_par : données "tom06700", charte absent'))
  assert.ok(ecarts.includes('ouvert : données true, charte false'))
})

test("le message d'échec nomme le défi, les valeurs et la commande à lancer", () => {
  const message = messageEcart('energie', '/x/site/donnees.json', ['version : données "1", charte "2"'])
  assert.match(message, /défi « energie »/)
  assert.match(message, /version : données "1", charte "2"/)
  assert.ok(message.includes(COMMANDE_REGENERER))
})

// Les vraies données du dépôt, si elles sont là : chaque défi doit porter la charte de son fichier.
test('site/donnees.json concorde avec les chartes de defis/ (Énergie, Eau 2, archive)', (t) => {
  const racine = fileURLToPath(new URL('../../', import.meta.url))
  const fichier = `${racine}site/donnees.json`
  if (!existsSync(fichier)) return t.skip('site/donnees.json absent')
  const { defis } = JSON.parse(readFileSync(fichier, 'utf8'))
  for (const d of defis) {
    const cheminCharte = `${racine}defis/${d.nom}/charte.json`
    if (!existsSync(cheminCharte)) continue
    const f = JSON.parse(readFileSync(cheminCharte, 'utf8'))
    const lu = (c, ouvert) => ({ version: c.version, signeePar: c.signee_par || null, ouvert, objectif: c.objectif })
    assert.deepEqual(ecartsCharte(lu(d.charte, d.ouvert), lu(f, f.ouvert)), [], messageEcart(d.nom, fichier, []))
  }
})
