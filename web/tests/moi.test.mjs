// « C'est mon compte » (reconnaissance locale). `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import vm from 'node:vm'
import { CLE_MOI, estPorteur, projetsDuCompte, regleMoi } from '../lib/moi.mjs'

const role = (fr) => ({ fr, en: fr })
const projets = [
  { slug: 'energie', participants: [{ compte: 'tom06700', role: role('porteur du projet') }] },
  { slug: 'eau-2', participants: [{ compte: 'ada', role: role('contributrice') }, { compte: 'tom06700', role: role('porteur du projet') }] },
  { slug: 'autre', participants: [{ compte: 'ada', role: role('contributrice') }] },
]

test('projetsDuCompte : ses projets et son rôle, rien pour un compte inconnu ou mal formé', () => {
  assert.deepEqual(projetsDuCompte('tom06700', projets).map((p) => `${p.slug}:${p.porteur}`), ['energie:true', 'eau-2:true'])
  assert.deepEqual(projetsDuCompte('ada', projets).map((p) => `${p.slug}:${p.porteur}`), ['eau-2:false', 'autre:false'])
  assert.deepEqual(projetsDuCompte('inconnu', projets), [])
  assert.deepEqual(projetsDuCompte('"><script>', projets), [])
  assert.equal(estPorteur(role('Porteuse du projet')), true)
})

test('regleMoi : seulement pour une valeur qui a la forme d’un @compte', () => {
  assert.match(regleMoi('tom06700'), /\[data-participants~="tom06700"\] \.si-pas-moi\{display:none!important\}/)
  for (const v of [null, '', '@tom', 'a"]{}*{display:none}', 'a'.repeat(40), '-a', 'a--b', 42]) assert.equal(regleMoi(v), null, String(v))
})

test('public/moi.js applique la même règle et revalide ce qu’il lit', () => {
  const code = readFileSync(fileURLToPath(new URL('../public/moi.js', import.meta.url)), 'utf8')
  const styles = []
  const attributs = []
  let stocke = null
  const window = { addEventListener: () => {}, localStorage: { getItem: (k) => (k === CLE_MOI ? stocke : null) } }
  const document = {
    getElementById: () => styles[0] ?? null,
    createElement: () => ({ id: '', textContent: '' }),
    head: { appendChild: (s) => styles.push(s) },
    documentElement: { setAttribute: (k) => attributs.push(k) },
  }
  vm.runInNewContext(code, { window, document })
  for (const v of ['tom06700', 'ada', 'a"]{}', '', 'x'.repeat(39)]) assert.equal(window.bigCallMoi.regle(v), regleMoi(v), v)
  assert.equal(window.bigCallMoi.cle, CLE_MOI)
  assert.deepEqual(attributs, ['data-js'])
  assert.equal(styles[0].textContent, '')
  stocke = 'a"]{}*{display:none}'
  window.bigCallMoi.appliquer()
  assert.equal(styles[0].textContent, '')
  stocke = 'tom06700'
  window.bigCallMoi.appliquer()
  assert.equal(styles[0].textContent, regleMoi('tom06700'))
})
